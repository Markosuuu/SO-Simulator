#!/usr/bin/env python

from hardware import *
import log

NEW_STATE        = '#NEW'
READY_STATE      = '#READY'
WAITING_STATE    = '#WAITING'
RUNNING_STATE    = '#RUNNING'
TERMINATED_STATE = '#TERMINATED'

## emulates a compiled program
class Program():

    def __init__(self, instructions):
        self._instructions = self.expand(instructions)

    @property
    def instructions(self):
        return self._instructions

    def addInstr(self, instruction):
        self._instructions.append(instruction)

    def expand(self, instructions):
        expanded = []
        for i in instructions:
            if isinstance(i, list):
                ## is a list of instructions
                expanded.extend(i)
            else:
                ## a single instr (a String)
                expanded.append(i)

        ## now test if last instruction is EXIT
        ## if not... add an EXIT as final instruction
        last = expanded[-1]
        if not ASM.isEXIT(last):
            expanded.append(INSTRUCTION_EXIT)

        return expanded

    def __repr__(self):
        return "Program({instructions})".format(instructions=self._instructions)

## emulates an Input/Output device controller (driver)
class IoDeviceController():

    def __init__(self, device):
        self._device = device
        self._waiting_queue = []
        self._currentPCB = None

    def runOperation(self, pcb, instruction):
        pair = {'pcb': pcb, 'instruction': instruction}
        # append: adds the element at the end of the queue
        self._waiting_queue.append(pair)
        # try to send the instruction to hardware's device (if is idle)
        self.__load_from_waiting_queue_if_apply()

    def getFinishedPCB(self):
        finishedPCB = self._currentPCB
        self._currentPCB = None
        self.__load_from_waiting_queue_if_apply()
        return finishedPCB

    def __load_from_waiting_queue_if_apply(self):
        if (len(self._waiting_queue) > 0) and self._device.is_idle:
            ## pop(): extracts (deletes and return) the first element in queue
            pair = self._waiting_queue.pop(0)
            #print(pair)
            pcb = pair['pcb']
            instruction = pair['instruction']
            self._currentPCB = pcb
            self._device.execute(instruction)


    def __repr__(self):
        return "IoDeviceController for {deviceID} running: {currentPCB} waiting: {waiting_queue}".format(deviceID=self._device.deviceId, currentPCB=self._currentPCB, waiting_queue=self._waiting_queue)

## emulates the  Interruptions Handlers
class AbstractInterruptionHandler():
    def __init__(self, kernel):
        self._kernel = kernel

    @property
    def kernel(self):
        return self._kernel

    def execute(self, irq):
        log.logger.error("-- EXECUTE MUST BE OVERRIDEN in class {classname}".format(classname=self.__class__.__name__))

    def enteringContextSwitch(self, pcb):

        if HARDWARE.cpu.pc == -1:
            self.kernel.runningPId = pcb.pId
            pcb.state = RUNNING_STATE
            self.kernel.dispatcher.load(pcb)
            log.logger.info("\n Executing program: {name}".format(name=pcb))
        
        elif self.kernel.scheduler.mustExpropiate(self.kernel.runningPId, pcb.pId): 
            PCBRunning = self.kernel.pcbTable.get(self.kernel.runningPId)

            self.kernel.dispatcher.save(PCBRunning)
            self.kernel.scheduler.add(self.kernel.runningPId)
            PCBRunning.state = READY_STATE

            self.kernel.runningPId = pcb.pId
            pcb.state = RUNNING_STATE
            self.kernel.dispatcher.load(pcb)
            log.logger.info("\n Executing program: {name}".format(name=pcb))
        
        else:
            pcb.state = READY_STATE
            self.kernel.scheduler.add(pcb.pId)

    def leavingContextSwitch(self, pcb):
        self.kernel.dispatcher.save(pcb)
        
        if self.kernel.scheduler.ready_queue:
            newPId = self.kernel.scheduler.getNext()
            newPCB = self.kernel.pcbTable.get(newPId)
            
            newPCB.state = RUNNING_STATE
            self.kernel.dispatcher.load(newPCB)
        else:
            HARDWARE.cpu.pc = -1
            self.kernel.gantt.printGantt()

class KillInterruptionHandler(AbstractInterruptionHandler):

    def execute(self, irq):
        log.logger.info(" Program Finished ")
        pid = self.kernel.runningPId
        pcb = self.kernel.pcbTable.get(pid)
        
        pcb.state = TERMINATED_STATE

        self.leavingContextSwitch(pcb)
        self.kernel.memoryManager.freeFrames(pcb.pageTable.values())
        
class IoInInterruptionHandler(AbstractInterruptionHandler):

    def execute(self, irq):
        operation = irq.parameters
        
        pid = self.kernel.runningPId
        pcb = self.kernel.pcbTable.get(pid)
        
        pcb.state = WAITING_STATE
        
        self.leavingContextSwitch(pcb)
        
        self.kernel.ioDeviceController.runOperation(pcb, operation)
        log.logger.info(self.kernel.ioDeviceController)

class IoOutInterruptionHandler(AbstractInterruptionHandler):

    def execute(self, irq):
        pcb = self.kernel.ioDeviceController.getFinishedPCB()

        self.enteringContextSwitch(pcb)

        log.logger.info(self.kernel.ioDeviceController)

class NewInterruptionHandler(AbstractInterruptionHandler):
    
    def execute(self, irq):
        
        path     = irq.parameters['path']
        program  = self._kernel.fileSystem.read(path)
        priority = irq.parameters['priority']
        
        pageTable = dict()
        progSize = len(program.instructions)
        frameSize = HARDWARE.mmu.frameSize

        necessaryFrames = progSize // frameSize

        if progSize % frameSize:
            necessaryFrames += 1

        for i in range(necessaryFrames):
            pageTable[i] = None

        pid = self.kernel.pcbTable.getNewPID()
        pcb_Properties = {
            'pid': pid,
            'path': path,
            'originalPriority': priority,
            'entryTick': HARDWARE.clock.currentTick,
            'pageTable': pageTable
        }

        pcb = PCB(pcb_Properties)

        self.kernel.pcbTable.add(pcb)
        self.kernel.gantt.addListPID(pcb)

        log.logger.info(" Program create ")

        self.enteringContextSwitch(pcb)
        log.logger.info(HARDWARE)

class TimeoutInterruptionHandler(AbstractInterruptionHandler):
    
    def execute(self, irq):
        pid = self.kernel.runningPId
        pcb = self.kernel.pcbTable.get(pid)

        if self.kernel.scheduler.ready_queue:
            self.kernel.scheduler.setMustExpropiate(True)
            self.leavingContextSwitch(pcb)
            self.kernel.scheduler.setMustExpropiate(False)
            self.kernel.scheduler.add(pcb.pId)
            pcb.state = READY_STATE
        else:
            HARDWARE.timer.reset()

class StatInterruptionHandler(AbstractInterruptionHandler):
    def execute(self, irq):        
        # Aging
        self.kernel.scheduler.applyAging()
        
        # Gantt
        # state_each_program es una lista de los estados de cada programa en ese tick
        state_each_program = self.kernel.pcbTable.listStatus()
        states_programs = [state[:3] for state in state_each_program]

        tick = HARDWARE.clock.currentTick
        self.kernel.gantt.add(tick, states_programs)
        
        # self.kernel.gantt.printGantt()

class PageFaultInterruptionHandler(AbstractInterruptionHandler):
    def execute(self, irq):

        pcbRunning = self.kernel.pcbTable.get(self.kernel.runningPId)
        
        program = self.kernel.fileSystem.read(pcbRunning.path)

        frame = self.kernel.loader.load(program, irq.parameters)

        pcbRunning.setPageTable(irq.parameters, frame)
        
        HARDWARE.mmu.setPageFrame(irq.parameters, frame)

class PCB():

    def __init__(self, properties):
        # self._baseDir          = properties['baseDir']
        self._pc               = 0
        self._pId              = properties['pid']
        self._state            = NEW_STATE
        self._path             = properties['path']
        self._pageTable        = properties['pageTable']
        self._originalPriority = properties['originalPriority']
        self._actualPriority   = self._originalPriority
        self._entryTick        = properties['entryTick']
    
    @property
    def pc(self):
        return self._pc
    
    @pc.setter
    def pc(self, pc):
        self._pc = pc

    @property
    def pId(self):
        return self._pId
    
    @property
    def state(self):
        return self._state
    
    @state.setter
    def state(self, state):
        self._state = state

    @property
    def path(self):
        return self._path

    @property
    def pageTable(self):
        return self._pageTable

    def setPageTable(self, key, value):
        self._pageTable[key] = value

    @property
    def originalPriority(self):
        return self._originalPriority

    @property
    def actualPriority(self):
        return self._actualPriority

    @actualPriority.setter
    def actualPriority(self, actualValue):
        self._actualPriority = actualValue

    @property
    def entryTick(self):
        return self._entryTick

    @entryTick.setter
    def entryTick(self, tick):
        self._entryTick = tick

    def __repr__(self):
        return self._path

class PCBTable():
    def __init__(self):
        self._table   = dict()
        self._pid     = 0
    
    @property
    def table(self):
        return self._table

    def add(self, pcb):
        self.table[pcb.pId] = pcb

    def get(self, pid):
        return self._table[pid]

    def getNewPID(self):
        self._pid += 1
        return self._pid
    
    def listPID(self):
        return list(self._table.keys())

    def listStatus(self):
        status_program = []
        for i in self.listPID():
            status_program.append(self.table[i].state)
        return status_program

class Loader():
    def __init__(self, kernel):
        self._kernel = kernel
        self._memoryUsage = [None for i in range(HARDWARE.memory.size // HARDWARE.mmu.frameSize)]
    
    def load(self, program, page):
        
        frameSize = HARDWARE.mmu.frameSize

        frame = self._kernel.memoryManager.allocFrame()

        listInstruction = program.instructions[page * frameSize : page * frameSize + 4]

        for i in range(len(listInstruction)):
            frameBaseDir = frame * frameSize
            offset       = i % frameSize
            
            HARDWARE.memory.write(frameBaseDir + offset, listInstruction[i])

        if not self._memoryUsage[frame] is None:
            pcb = self._kernel.pcbTable.get(self._memoryUsage[frame]["pid"])
            pcb.setPageTable(self._memoryUsage[frame]["page"], None)

        frameUsage = {
            "pid": self._kernel.runningPId,
            "page": page
        }

        self._memoryUsage[frame] = frameUsage

        return frame
    


class Dispatcher():

    def __init__(self, kernel):
        self._kernel = kernel

    def load(self, pcb):
        HARDWARE.cpu.pc = pcb.pc

        HARDWARE.mmu.resetTLB
        for i in pcb.pageTable:
            HARDWARE.mmu.setPageFrame(i, pcb.pageTable[i])

        self._kernel.runningPId = pcb.pId
        HARDWARE.timer.reset()
        
    def save(self, pcb):
        pcb.pc = HARDWARE.cpu.pc
        HARDWARE.cpu.pc = 0

class AbstractScheduler():
    
    def __init__(self, kernel):
        self._ready_queue = []
        self._kernel      = kernel
        self._agingValue  = 5

    @property
    def kernel(self):
        return self._kernel
    
    def mustExpropiate(self, pidRunning, pidToAdd):
        log.logger.error("-- Subclass responsability {classname}".format(classname=self.__class__.__name__))

    def add(self, pcb):
        log.logger.error("-- Subclass responsability {classname}".format(classname=self.__class__.__name__))

    def getNext(self):
        return self._ready_queue.pop(0)

    def applyAging(self):
        pass
    
    @property
    def ready_queue(self):
        return self._ready_queue

    @property
    def agingValue(self):
        return self._agingValue

class FCFS_Scheduler(AbstractScheduler):
    def add(self, pid):
        self._ready_queue.append(pid)

    def mustExpropiate(self, pidRunning, pidToAdd):
        return False

class Abstract_Prio_Scheduler(AbstractScheduler):

    def __init__(self, kernel):
        super().__init__(kernel)
        self._ready_queue = dict()

    def add(self, pid):
        newPCB = self.kernel.pcbTable.get(pid)
        newPCB.actualPriority = newPCB.originalPriority
        newPCB.entryTick = HARDWARE.clock.currentTick

        try:
            self._ready_queue[newPCB.actualPriority]
        except KeyError:
            self._ready_queue[newPCB.actualPriority] = [pid]
        else:
            self._ready_queue[newPCB.actualPriority].append(pid)

    def getNext(self):
        for priority in sorted(self._ready_queue.keys()):
            if self._ready_queue[priority]:
                return self._ready_queue[priority].pop(0)

    def applyAging(self):
        
        for pid in self.ready_queue:
            pcb = self.kernel.pcbTable.get(pid)
            priority = pcb.actualPriority

            ticksSinceEntry = HARDWARE.clock.currentTick - pcb.entryTick
            ticksSinceLastAging = ticksSinceEntry % self.kernel.scheduler.agingValue

            if ticksSinceEntry > 0 and ticksSinceLastAging == 0 and priority > 0:
                self._ready_queue[priority].remove(pid)
                
                try:
                    self._ready_queue[priority - 1]
                except KeyError:
                    self._ready_queue[priority - 1] = [pid]
                else:
                    self._ready_queue[priority - 1].append(pid)

                pcb.actualPriority -= 1

    @property
    def ready_queue(self):
        return [pid for priority in sorted(self._ready_queue.keys()) for pid in self._ready_queue[priority]]

class Prio_NoPreemptive_Scheduler(Abstract_Prio_Scheduler):
    
    def mustExpropiate(self, pidRunning, pidToAdd):
        return False
        
class Prio_Preemptive_Scheduler(Abstract_Prio_Scheduler):
    
    def mustExpropiate(self, pidRunning, pidToAdd):
        
        if pidRunning != -1:
            pcbInCPU = self.kernel.pcbTable.get(pidRunning)

        pcbToAdd = self.kernel.pcbTable.get(pidToAdd)
        return pidRunning == -1 or pcbInCPU.actualPriority > pcbToAdd.actualPriority
    
class RR_Scheduler(AbstractScheduler):

    def __init__(self, kernel):
        super().__init__(kernel)
        HARDWARE.timer.quantum = 4
        self._mustExpropiate   = False

    
    def add(self, pid):
        self._ready_queue.append(pid)

    def mustExpropiate(self, pidRunning, pidToAdd):
        return self._mustExpropiate
    
    def setMustExpropiate(self, value):
        self._mustExpropiate = value

        # declarar un setter para mustExpropiate en RR para quantum = time

class Gantt_Chart():
    def __init__(self, kernel):
        self._kernel    = kernel
        self._gantt     = {' ': []}
    
    def addListPID(self, elem):
        self._gantt[' '].append(elem)

    def add(self, tick, list_Status):
        self._gantt[tick] = list_Status

    def printGantt(self):
        # if HARDWARE.clock.currentTick == HARDWARE.memory.size:
        print(tabulate(
            self._gantt,   
            'keys', 
            "simple"))

class MemoryManager():
    
    def __init__(self):
        self._frameSize = HARDWARE.mmu.frameSize
        self._freeFramesList = [i for i in range(HARDWARE.memory.size // self._frameSize)]

    def allocFrame(self):
        if self._freeFramesList:
            frame = self._freeFramesList.pop(0)
        else:
            frame = HARDWARE.mmu.lastUsedFrame

        return frame

    def freeFrames(self, listFrames):
        for frame in listFrames:
            if not frame is None:
                self._freeFramesList.append(frame)

    @property
    def freeFramesList(self):
        return self._freeFramesList

    @property
    def totalFreeMemory(self):
        return len(self._freeFramesList) * self._frameSize

class FileSystem():
    def __init__(self):
        self._storage = dict()

    def write(self, path, program):
        self._storage[path] = program

    def read(self, path):
        return self._storage[path]

# emulates the core of an Operative System
class Kernel():

    # Schedulers: 
    # FCFS_Scheduler, Prio_NoPreemptive_Scheduler, Prio_Preemptive_Scheduler, RR_Scheduler
    # Si el Scheduler es RR, el quantum se define en la clase.
    # Si el Scheduler es Prio, el aging se define en la clase.

    def __init__(self):
        self._scheduler   = Prio_NoPreemptive_Scheduler(self)
        self._pcbTable    = PCBTable()
        self._dispatcher  = Dispatcher(self)
        self._runningPId  = -1
        self._gantt       = Gantt_Chart(self)
        HARDWARE.cpu.enable_stats = True
        
        HARDWARE.mmu.frameSize = 4
        self._loader        = Loader(self)
        self._memoryManager = MemoryManager()
        self._fileSystem    = FileSystem()

        ## setup interruption handlers
        killHandler = KillInterruptionHandler(self)
        HARDWARE.interruptVector.register(KILL_INTERRUPTION_TYPE, killHandler)

        ioInHandler = IoInInterruptionHandler(self)
        HARDWARE.interruptVector.register(IO_IN_INTERRUPTION_TYPE, ioInHandler)

        ioOutHandler = IoOutInterruptionHandler(self)
        HARDWARE.interruptVector.register(IO_OUT_INTERRUPTION_TYPE, ioOutHandler)
        
        newHandler = NewInterruptionHandler(self)
        HARDWARE.interruptVector.register(NEW_INTERRUPTION_TYPE, newHandler)
        
        timeOutHandler = TimeoutInterruptionHandler(self)
        HARDWARE.interruptVector.register(TIMEOUT_INTERRUPTION_TYPE, timeOutHandler)
        
        statsHandler = StatInterruptionHandler(self)
        HARDWARE.interruptVector.register(STAT_INTERRUPTION_TYPE, statsHandler)

        pageFaultHandler = PageFaultInterruptionHandler(self)
        HARDWARE.interruptVector.register(PAGE_FAULT_INTERRUPTION_TYPE, pageFaultHandler)

        ## controls the Hardware's I/O Device
        self._ioDeviceController = IoDeviceController(HARDWARE.ioDevice)
       
    @property
    def ioDeviceController(self):
        return self._ioDeviceController

    @property
    def scheduler(self):
        return self._scheduler

    @property
    def loader(self):
        return self._loader
    
    @property
    def pcbTable(self):
        return self._pcbTable
    
    @property
    def dispatcher(self):
        return self._dispatcher

    @property
    def runningPId(self):
        return self._runningPId
    
    @runningPId.setter
    def runningPId(self, pid):
        self._runningPId = pid

    @property
    def gantt(self):
        return self._gantt

    @property
    def memoryManager(self):
        return self._memoryManager

    @property
    def fileSystem(self):
        return self._fileSystem

    ## emulates a "system call" for programs execution
    def run(self, path, priority):
        
        parameters = {'priority': priority, 'path': path}
        newIRQ = IRQ(NEW_INTERRUPTION_TYPE, parameters)
        HARDWARE.interruptVector.handle(newIRQ)

    def __repr__(self):
        return "Kernel "
