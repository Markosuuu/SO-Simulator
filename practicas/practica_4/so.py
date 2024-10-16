#!/usr/bin/env python

from hardware import *
import log

NEW_STATE = '#NEW'
READY_STATE = '#READY'
WAITING_STATE = '#WAITING'
RUNNING_STATE = '#RUNNING'
TERMINATED_STATE = '#TERMINATED'

## emulates a compiled program
class Program():

    def __init__(self, name, instructions):
        self._name = name
        self._instructions = self.expand(instructions)

    @property
    def name(self):
        return self._name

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
        return "Program({name}, {instructions})".format(name=self._name, instructions=self._instructions)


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


class KillInterruptionHandler(AbstractInterruptionHandler):

    def execute(self, irq):
        log.logger.info(" Program Finished ")
        pid = self.kernel.runningPId


        pcb = self.kernel.pcbTable.get(pid)
        self.kernel.dispatcher.save(pcb)
        pcb.state = TERMINATED_STATE
        self.kernel.pcbTable.remove(pid)

        if self.kernel.scheduler.ready_queue:
            nextPId = self.kernel.scheduler.getNext()
            nextPCB = self.kernel.pcbTable.get(nextPId)

            self.kernel.dispatcher.load(nextPCB)
        else:
            HARDWARE.cpu.pc = -1

class IoInInterruptionHandler(AbstractInterruptionHandler):

    def execute(self, irq):
        operation = irq.parameters
        pid = self.kernel.runningPId

        # PCB del programa running
        pcb = self.kernel.pcbTable.get(pid)

        self.kernel.dispatcher.save(pcb)
        pcb.state = WAITING_STATE
        
        if self.kernel.scheduler.ready_queue:
            newPId = self.kernel.scheduler.getNext()
            newPCB = self.kernel.pcbTable.get(newPId)
            
            self.kernel.dispatcher.load(newPCB)
        else:
            HARDWARE.cpu.pc = -1
        
        self.kernel.ioDeviceController.runOperation(pcb, operation)
        log.logger.info(self.kernel.ioDeviceController)

        log.logger.info(self.kernel.scheduler._ready_queue)



class IoOutInterruptionHandler(AbstractInterruptionHandler):

    def execute(self, irq):
        pcb = self.kernel.ioDeviceController.getFinishedPCB()

        if self.kernel.scheduler.mustExpropiate(self.kernel.runningPId, pcb.pId):
            self.kernel.dispatcher.save(self.kernel.runningPId)
            # HARDWARE.cpu.pc = pcb.pc
            self.kernel.dispatcher.load(pcb)
            pcb.state = RUNNING_STATE
        elif HARDWARE.cpu.pc == -1:
            # HARDWARE.cpu.pc = pcb.pc
            self.kernel.dispatcher.load(pcb)
            pcb.state = RUNNING_STATE
        else:
            self.kernel.scheduler.add(pcb.pId)
            pcb.state = READY_STATE

        log.logger.info(self.kernel.ioDeviceController)

        log.logger.info(self.kernel.scheduler._ready_queue)

class NewInterruptionHandler(AbstractInterruptionHandler):
    
    def execute(self, irq):
        
        program = irq.parameters['program']
        priority = irq.parameters['priority']

        baseDir = self.kernel.loader.load(program)

        pid = self.kernel.pcbTable.getNewPID()
        pcb = PCB(baseDir, pid, program.name, priority)

        self.kernel.pcbTable.add(pcb)

        log.logger.info(" Program create ")        
        if self.kernel.scheduler.mustExpropiate(self.kernel.runningPId, pid):
            self.kernel.dispatcher.save(self.kernel.runningPId)
            # HARDWARE.cpu.pc = 0
            self.kernel.runningPId = pid
            pcb.state = RUNNING_STATE
            self.kernel.dispatcher.load(pcb)
            log.logger.info("\n Executing program: {name}".format(name=program.name))
        elif HARDWARE.cpu.pc == -1:
            self.kernel.runningPId = pid
            pcb.state = RUNNING_STATE
            self.kernel.dispatcher.load(pcb)
            log.logger.info("\n Executing program: {name}".format(name=program.name))
        else:
            self.kernel.scheduler.add(pid)
            pcb.state = READY_STATE

        log.logger.info(HARDWARE)
        log.logger.info(self.kernel.scheduler._ready_queue)


class PCB():
    def __init__(self, baseDir, pId, path, priority):
        self._baseDir = baseDir
        self._pc = 0
        self._pId = pId
        self._state = NEW_STATE
        self._path = path
        self._priority = priority


    @property
    def baseDir(self):
        return self._baseDir
    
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
    def priority(self):
        return self._priority

    def __repr__(self):
        return self._path

class PCBTable():
    def __init__(self):
        self._table = dict()
        self._pid = 0
    
    @property
    def table(self):
        return self._table

    def add(self, pcb):
        self.table[pcb.pId] = pcb

    def get(self, pid):
        return self._table[pid]

    def remove(self, pid):
        del self._table[pid]
    
    def getNewPID(self):
        self._pid += 1
        return self._pid

class Loader():
    def __init__(self):
        # freeMemoryPointer
        self._freeMemoryPointer = 0
    
    def load(self, program):
        # loads the program in main memory
        progSize = len(program.instructions)

        maxDir = self._freeMemoryPointer + progSize

        baseDir = self._freeMemoryPointer

        for index in range(0, progSize):
            inst = program.instructions[index]
            HARDWARE.memory.write(index + baseDir, inst)

        self._freeMemoryPointer = maxDir

        return baseDir

class Dispatcher():

    def __init__(self, kernel):
        self._kernel = kernel

    def load(self, pcb):
        HARDWARE.cpu.pc = pcb.pc
        HARDWARE.mmu.baseDir = pcb.baseDir
        self._kernel.runningPId = pcb.pId
        # Debe avisar al timer del quantum para resetearlo

    def save(self, pcb):
        pcb.pc = HARDWARE.cpu.pc
        HARDWARE.cpu.pc = 0

class AbstractScheduler():
    
    def __init__(self, kernel):
        self._ready_queue = []
        self._kernel = kernel

    @property
    def kernel(self):
        return self._kernel
    
    def mustExpropiate(self, pidRunning, pidToAdd):
        log.logger.error("-- Subclass responsability {classname}".format(classname=self.__class__.__name__))

    def add(self, pcb):
        log.logger.error("-- Subclass responsability {classname}".format(classname=self.__class__.__name__))

    def getNext(self):
        return self._ready_queue.pop(0)
    
    @property
    def ready_queue(self):
        return self._ready_queue
    

class FCFS_Scheduler(AbstractScheduler):
    def add(self, pid):
        self._ready_queue.append(pid)

    def mustExpropiate(self, pidRunning, pidToAdd):
        return False

class Prio_NoPreemptive_Scheduler(AbstractScheduler):
    
    
    def add(self, pid):
        newPCB = self.kernel.pcbTable.get(pid)

        aux_queue1 = []
        aux_queue2 = self._ready_queue

        for id in self._ready_queue:
            pcb = self.kernel.pcbTable.get(id)

            if pcb.priority < newPCB.priority:
                aux_queue1.append(aux_queue2.pop(0))
        
        aux_queue1.append(pid)
        self._ready_queue = aux_queue1 + aux_queue2
    
    def mustExpropiate(self, pidRunning, pidToAdd):
        return False
        
class Prio_Preemptive_Scheduler(AbstractScheduler):
    
    def add(self, pid):
        newPCB = self.kernel.pcbTable.get(pid)

        aux_queue1 = []
        aux_queue2 = self._ready_queue

        for id in self._ready_queue:
            pcb = self.kernel.pcbTable.get(id)

            if pcb.priority < newPCB.priority:
                aux_queue1.append(aux_queue2.pop(0))
        
        aux_queue1.append(pid)
        self._ready_queue = aux_queue1 + aux_queue2
    
    def mustExpropiate(self, pidRunning, pidToAdd):
        
        if pidRunning != -1:
            pcbInCPU = self.kernel.pcbTable.get(pidRunning)

        pcbToAdd = self.kernel.pcbTable.get(pidToAdd)
        return pidRunning == -1 or pcbInCPU.priority > pcbToAdd.priority
    


# emulates the core of an Operative System
class Kernel():

    # Schedulers: 
    # FCFS_Scheduler, Prio_NoPreemptive_Scheduler, Prio_Preemptive_Scheduler, RR_Scheduler

    def __init__(self):
        self._scheduler   = Prio_Preemptive_Scheduler(self)
        self._loader      = Loader()
        self._pcbTable    = PCBTable()
        self._dispatcher  = Dispatcher(self)
        self._runningPId  = -1

        ## setup interruption handlers
        killHandler = KillInterruptionHandler(self)
        HARDWARE.interruptVector.register(KILL_INTERRUPTION_TYPE, killHandler)

        ioInHandler = IoInInterruptionHandler(self)
        HARDWARE.interruptVector.register(IO_IN_INTERRUPTION_TYPE, ioInHandler)

        ioOutHandler = IoOutInterruptionHandler(self)
        HARDWARE.interruptVector.register(IO_OUT_INTERRUPTION_TYPE, ioOutHandler)
        
        newHandler = NewInterruptionHandler(self)
        HARDWARE.interruptVector.register(NEW_INTERRUPTION_TYPE, newHandler)
        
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


    ## emulates a "system call" for programs execution
    def run(self, program, priority):
        parameters = {'program': program, 'priority': priority}
        newIRQ = IRQ(NEW_INTERRUPTION_TYPE, parameters)
        HARDWARE.interruptVector.handle(newIRQ)

    def __repr__(self):
        return "Kernel "

