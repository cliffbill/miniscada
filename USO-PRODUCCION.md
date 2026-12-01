# Uso: producto, cierre e informes

MiniScada guarda cada cierre en `datos\miniscada.db`, junto al programa (la carpeta del exe, o la carpeta del proyecto si se arranca en desarrollo). Un solo proceso escribe ese archivo. Las otras computadoras entran por el navegador y no abren la base.

## Fijar el producto

En el tablero, abra **Ajustes**. El código es obligatorio. El nombre y la descripción se pueden dejar vacíos. **Iniciar producto** deja la corrida abierta; no escribe un cierre ni pulsa el PLC. El tablero muestra el producto activo. Si ya hay una corrida abierta, hay que cerrarla antes de iniciar otra. La corrida abierta sigue ahí aunque se reinicie el programa.

## Cerrar la producción

**Cerrar producción** es lo único que guarda una fila. Exige una corrida abierta y el PLC en línea. Si el PLC está fuera de línea, no guarda nada y no pulsa los reset. Si el guardado sale bien, pulsa M39, M40 y M43 (cada uno en 1 unos 150 ms y de vuelta en 0) y cierra la corrida.

GPM queda como la lectura de ese instante, no como un promedio. Los botones **Reset** de Ajustes solo pulsan su bit: no crean una fila.

## Informes

El enlace **Informes** abre la misma aplicación en `/informes`. Se puede filtrar por fechas, código de producto y número de PLC. Ahí están el resumen por producto, el detalle de cada cierre y la descarga CSV.

## Respaldo

Cierre MiniScada y copie `datos\miniscada.db`. Con el programa abierto el archivo puede estar a medias.

## Variables 6 a 10

Esas cinco casillas vienen apagadas, con dirección 0. No se leen ni se muestran hasta que, en `config.json`, se ponga la dirección real y `"enabled": true`. Guardar Ajustes no borra esas etiquetas, ni el producto abierto, ni la base.
