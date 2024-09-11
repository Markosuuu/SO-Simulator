#!/usr/bin/env python

from hardware import *
import log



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
        if self.kernel.has_more_programs():
            log.logger.info("Program Finished")
        else:
            log.logger.info("All programs finished")
            HARDWARE.switchOff()
        # self.kernel.programCompleted = True
        self.kernel.setProgramCompleted(True)


# emulates the core of an Operative System
class Kernel():

    def __init__(self):
        self._remaining_programs = 0
        self._programCompleted = False
        ## setup interruption handlers
        killHandler = KillInterruptionHandler(self)
        HARDWARE.interruptVector.register(KILL_INTERRUPTION_TYPE, killHandler)

    def load_program(self, program):
        # loads the program in main memory  
        progSize = len(program.instructions)
        for index in range(0, progSize):
            inst = program.instructions[index]
            HARDWARE.memory.write(index, inst)

    ## emulates a "system call" for programs execution  
    def run(self, program):
        self.load_program(program)

        # set CPU program counter at program's first intruction
        HARDWARE.cpu.pc = 0
        self._remaining_programs -= 1

        log.logger.info("\n Executing program: {name}".format(name=program.name))
        log.logger.info(HARDWARE)

        self._programCompleted = False

        #esperamos a que el programa termine o a que no haya mas programas para dejar correr el kernel
        while self.has_more_programs() and not self._programCompleted:
            sleep(1)

    def executeBatch(self, batch):
        self._remaining_programs = len(batch)

        for program in batch:
            self.run(program)

    def has_more_programs(self):
        return self._remaining_programs > 0

    @property
    def programCompleted(self):
        return self._programCompleted

    # @programCompleted.setter
    # def programCompleted(self, value):
    #     self._programCompleted = value

    #no super como hacer funcionar el setter
    def setProgramCompleted(self, value):
        self._programCompleted = value
        

    def __repr__(self):
        return "Kernel "