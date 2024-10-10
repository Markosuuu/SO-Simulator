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

        if self.kernel.has_more_programs():
            nextPId = self.kernel.ready_queue.pop(0)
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
        
        if self.kernel.has_more_programs():
            newPId = self.kernel.ready_queue.pop(0)
            newPCB = self.kernel.pcbTable.get(newPId)
            self.kernel.dispatcher.load(newPCB)
        else:
            HARDWARE.cpu.pc = -1
        
        self.kernel.ioDeviceController.runOperation(pcb, operation)
        log.logger.info(self.kernel.ioDeviceController)

class IoOutInterruptionHandler(AbstractInterruptionHandler):

    def execute(self, irq):
        pcb = self.kernel.ioDeviceController.getFinishedPCB()

        if HARDWARE.cpu.pc == -1:
            HARDWARE.cpu.pc = pcb.pc
            self.kernel.dispatcher.load(pcb)
            pcb.state = RUNNING_STATE
        else:
            self.kernel.ready_queue.append(pcb.pId)
            pcb.state = READY_STATE

        log.logger.info(self.kernel.ioDeviceController)

class NewInterruptionHandler(AbstractInterruptionHandler):
    
    def execute(self, irq):
        
        program = irq.parameters

        baseDir = self.kernel.loader.load(program)

        pid = self.kernel.pcbTable.getNewPID()
        pcb = PCB(baseDir, pid, program.name)

        self.kernel.pcbTable.add(pcb)

        log.logger.info(" Program create ")
        
        if HARDWARE.cpu.pc == -1:
            HARDWARE.cpu.pc = 0
            self.kernel.runningPId = pid
            pcb.state = RUNNING_STATE
            self.kernel.dispatcher.load(pcb)
            log.logger.info("\n Executing program: {name}".format(name=program.name))
        else:
            self.kernel.ready_queue.append(pid)
            pcb.state = READY_STATE

        log.logger.info(HARDWARE)

class PCB():
    def __init__(self, baseDir, pId, path):
        self._baseDir = baseDir
        self._pc = 0
        self._pId = pId
        self._state = NEW_STATE
        self._path = path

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

    def save(self, pcb):
        pcb.pc = HARDWARE.cpu.pc
        HARDWARE.cpu.pc = 0

# emulates the core of an Operative System
class Kernel():

    def __init__(self):
        self._ready_queue = []
        self._loader = Loader()
        self._pcbTable = PCBTable()
        self._dispatcher = Dispatcher(self)
        self._runningPId = -1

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
    def ready_queue(self):
        return self._ready_queue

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
    def run(self, program):
        newIRQ = IRQ(NEW_INTERRUPTION_TYPE, program)
        HARDWARE.interruptVector.handle(newIRQ)
        
    def has_more_programs(self):
        return len(self._ready_queue) > 0

    def __repr__(self):
        return "Kernel "

