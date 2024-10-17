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