# Propuesta MiniScada — Registro de producción e informes

**Fecha:** 23 de noviembre de 2026  
**De:** Proveedor de MiniScada  
**Asunto:** Registro del cierre de producción e informes en el programa actual

## Objeto

Cuando la producción cambia de producto, los contadores del PLC se ponen en cero y las cifras acumuladas se pierden. MiniScada las guardará primero y, a continuación, ejecutará el reset que el programa ya realiza.

Cada cierre quedará como un registro consultable en el mismo programa, con los datos necesarios para los informes.

## El mismo programa

Esta propuesta corresponde al MiniScada ya instalado: el mismo ejecutable, el mismo tablero y el mismo paquete. El tablero de línea sigue mostrando las lecturas en vivo. Se añaden el producto activo, el cierre de producción y la sección Informes.

## Inicio de la producción

Al comenzar, en Ajustes se indica el producto:

- Código de producto, obligatorio.
- Nombre, opcional.
- Descripción, opcional.

El tablero muestra el producto activo. En este momento no se escribe un cierre de producción y no se envía ningún reset al PLC.

## Cierre de la producción

Una sola acción realiza dos pasos, en este orden:

1. Escribe una fila detallada con las lecturas de ese cierre.
2. Solo si el guardado tiene éxito, envía los pulsos de reset. Los contadores vuelven a cero. No quedan retenidos en 1.

Si el guardado falla, el reset no se ejecuta. Las cifras siguen en el PLC y el cierre puede repetirse cuando el registro quede guardado.

El control es firme: sin guardado correcto, no hay reset.

## El navegador no borra el PLC

Cerrar el navegador deja los valores en el PLC. Los contadores permanecen allí hasta que el cierre queda registrado.

El programa puede mostrar el aviso del navegador al salir de la página. Ese aviso es un recordatorio para quien opera la pantalla. No impide cerrar la ventana y no sustituye el registro del cierre.

## Base de datos

Los cierres se guardan en SQLite, en un solo archivo bajo `C:\MiniScada\datos`, en el disco local de la computadora donde corre MiniScada. Esa carpeta queda fuera de cualquier ubicación sincronizada.

Un solo proceso de MiniScada escribe en ese archivo. Las demás computadoras abren la dirección IP de MiniScada en el navegador y, desde allí, ven el tablero, consultan los informes y registran el cierre. Esas computadoras no abren el archivo de la base de datos.

Varias personas pueden consultar los informes al mismo tiempo. Si se solicitan dos cierres a la vez, MiniScada los atiende uno después del otro: queda un solo registro y un solo reset.

## Datos de cada registro

Cada fila guardada incluye:

- Número de PLC.
- Dirección IP del PLC.
- Fecha y hora de ingreso del registro.
- Fecha y hora del reset.
- Código, nombre y descripción del producto.
- Lecturas: cajas, GPM, paros, tiempo total de paro, tiempo de paro por orden y estado de máquina.

El GPM guardado en cada cierre es la lectura de ese momento, no el promedio de toda la corrida.

Esos campos permiten el resumen, el detalle y la exportación de esta entrega, y quedan disponibles para informes posteriores sobre el mismo archivo.

## Informes

En el mismo programa se añade la sección Informes:

- Filtro por rango de fechas, por producto y por PLC.
- Resumen por producto.
- Detalle de cada cierre.
- Exportación a CSV.

## Alcance

Cada fila lleva el número de PLC. Así, un segundo equipo podrá distinguirse en el historial cuando se incorpore más adelante. Esta propuesta no incluye la conexión de un segundo PLC.

Tampoco incluye historial cada 500 ms, contraseñas de usuario, direcciones de PLC distintas por producto, informes en PDF, enlace con un ERP ni un rediseño visual del tablero. El precio fijo cubre únicamente el trabajo descrito en este documento.

## Horas

| Trabajo | Horas |
| --- | ---: |
| Producto activo en Ajustes y en el tablero | 3 |
| Cierre: una fila y reset solo si el guardado tiene éxito | 7 |
| Base de datos local y un solo proceso escritor | 4 |
| Informes: filtros, resumen, detalle y exportación CSV | 7 |
| Pruebas sobre el programa actual, paquete y nota de uso | 4 |
| **Total** | **25** |

## Precio

El precio de este alcance es fijo: mil dólares estadounidenses.

| Concepto | Detalle | Importe |
| --- | --- | ---: |
| Honorarios | 25 horas a USD 40 | USD 1.000 |
| **Total** | Precio fijo de este alcance | **USD 1.000** |

## Plazo

La entrega queda en 1 a 2 semanas.

## Forma de pago

- 50 % para iniciar el trabajo: USD 500.
- 50 % contra la entrega del programa empaquetado: USD 500.

## Entrega

Se entrega el paquete actualizado de MiniScada, con la base de datos local y la sección Informes, más una nota breve de uso. La nota explica cómo fijar el producto, cómo cerrar la producción y cómo respaldar el archivo de la base: se copia con el programa cerrado.

## Aceptación

Acepto el alcance descrito en esta propuesta, el precio fijo de USD 1.000 y la fecha del 23 de noviembre de 2026.
