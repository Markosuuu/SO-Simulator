# Grupo 13
https://gitlab.com/cursos_so/2024s2

## Integrantes:

| Nombre y Apellido  |      Mail                       |     usuario Gitlab    |
|------------------- |-------------------------------- |---------------------- |
| Monteros Ruben     | monterosrubendario@gmail.com    | 01R4D                 |
| Díaz Marcos        | ma.nahuel.d@gmail.com           | Markosuuu             |




----------------------------------------------------------------

## Entregas:

### Práctica 1:

**Aprobada**

----------------------------------------------------------------

### Práctica 2:

**Aprobada**

Esta muy bien. 

Detalles:

- El valor de verdad de una lista vacia es False, y si tiene elementos es True, asi que [aca](https://gitlab.com/24-s2-13/grupo-13/-/blob/df3601463c3589305be93a93ebad62370dbc3fb5/practicas/practica_2/so.py#L109) no es necesario calcular la longitud de la lista. Con devolver la lista es suficiente:
    ```python
        return self._ready_queue
    ```
    Y el if en el [`KillInterruptionHandler`](https://gitlab.com/24-s2-13/grupo-13/-/blob/df3601463c3589305be93a93ebad62370dbc3fb5/practicas/practica_2/so.py#L65) funciona igual.
    De todos modos es un detalle menor, se los comento para que lo sepan, no es necesario corregirlo

----------------------------------------------------------------

### Práctica 3:

**Aprobada**

Esta bastante correcta, también. Hay algunos detalles que marco para que los tengan en cuenta en prácticas siguientes. No es necesario corregirlos en ésta.

Detalles:
- Al igual que la práctica anterior señalo que [no es necesario preguntar por la longitud de la lista](https://gitlab.com/24-s2-13/grupo-13/-/blob/fe1f76015ff8c9868ab8779cb7c49285cda620cc/practicas/practica_3/so.py#L338) para saber si tiene elementos.
- El codigo final de `NewInterruptionHandler` e `IoOutInterruptionHandler` es el mismo:
  ```python
    if self.kernel.has_more_programs():
        nextPId = self.kernel.ready_queue.pop(0)
        nextPCB = self.kernel.pcbTable.get(nextPId)
        self.kernel.dispatcher.load(nextPCB)
    else:
        HARDWARE.cpu.pc = -1
  ```
  Podria refactorizarse en una funcion aparte (por ejemplo en la superclase `AbstractInterruptionHandler` o en `Kernel`) para no repetir código, y llamar en ambos lugares a la misma función. Lo mismo pasa con el final de `KillInterruptionHandler` e `IoInInterruptionHandler`.
  
  La importancia de no repetir código es evitar introducir potenciales errores: por ejemplo si al modificar una de las funciones nos olvidamos de modificar la otra, tendremos comportamientos distintos. Si el código aparece solo una vez, no hay forma de tener comportamientos distintos.

----------------------------------------------------------------

### Práctica 4:

**Aprobada**

Detalles:
- Esta muy bien
- Muy bien el Gantt
- Esta bien implementado el Aging
- Nada que corregir. Hay algunos detalles de estilo pero son a criterio de cada uno, (por ejemplo, yo resolveria con un `if/else` en lugar de un `try/except/else` [aca](https://gitlab.com/24-s2-13/grupo-13/-/blob/0fe18677c87970aa9a214e30692770ebb6ff4f8f/practicas/practica_4/so.py#L402) y [aca](https://gitlab.com/24-s2-13/grupo-13/-/blob/0fe18677c87970aa9a214e30692770ebb6ff4f8f/practicas/practica_4/so.py#L426))
  Algo tipo
  ```python
        if newPCB.actualPriority in self._ready_queue:
            self._ready_queue[newPCB.actualPriority].append(pid)
        else:
            self._ready_queue[newPCB.actualPriority] = [pid]
  ```

---------------------------------------------------------------- 

### Práctica 5:

**Aprobada**

Detalles:

- Esta paginando correctamente
- Unico detalle, en el [run](https://gitlab.com/24-s2-13/grupo-13/-/blob/72f7a6abf8ba8199b647d2dea6f063529e839f7b/practicas/practica_5/so.py#L618) del kernel, no deberia acceder al fileSystem. Solo deberia pasar el path a la interrupcion para que sea la interrupcion (o el loader) la que interactue con el filesystem. La interrupcion deberia ser un objeto muy pequeño, no tiene sentido transmitir todo el contenido del programa en la misma.


---------------------------------------------------------------- 

### Práctica 6:

**Entregada**

Detalles:

- No deberia cargar ninguna pagina en la interrupcion de New. Solo se cargan paginas al haber un PageFault.
  Es decir, la primera vez se crea el PCB con la pageTable vacia, sin cargar nada en memoria. Recien al intentar acceder a la primera instruccion se produce el PageFault que carga la primera pagina.
- Esta pensada la seleccion de victima, pero no implementada (veo la variable `_victim` pero no se settea)