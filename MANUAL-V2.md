# Manual de MiniScada v2

El mismo programa sirve en la línea y para consultar los cierres. Este texto describe lo que el programa hace hoy, en la carpeta `MiniScada-v2`, rama `v2`.

## Parte 1. Uso en planta

### Dónde se abre

En la PC que ejecuta MiniScada, el tablero está en `http://127.0.0.1:8080`.

Otra PC o una tablet de la misma red abre `http://<IP-de-esa-PC>:8080`. Esas pantallas no abren el archivo de la base: solo usan el navegador. Un solo proceso escribe los cierres.

Si otra PC no entra, en la PC del programa hay que permitir la entrada por el puerto TCP 8080. El programa escucha en todas las interfaces de esa PC (`0.0.0.0`), puerto 8080.

### Iniciar la producción

En el tablero, abra **Ajustes**.

- **Código** es obligatorio (hasta 80 caracteres).
- **Nombre** se puede dejar vacío (hasta 120).
- **Descripción** se puede dejar vacía (hasta 500).

**Iniciar producto** deja la corrida abierta. En ese momento no se guarda un cierre y no se envía ningún pulso al PLC. El tablero muestra `Producto:` con el código, el nombre si lo hay, y la descripción debajo.

La corrida queda en la base. Sigue ahí si se cierra el navegador o si se reinicia el programa.

Con una corrida abierta no se puede cambiar el producto. Los campos y **Iniciar producto** quedan bloqueados, y el programa responde que ya hay una producción abierta. Primero hay que cerrarla.

### Cerrar la producción

**Cerrar producción** es lo que guarda el informe. Pide confirmación. El orden es este:

1. Comprueba que hay una corrida abierta, que no está en simulación y que el PLC está en línea con lecturas.
2. Guarda una fila con el producto y con las lecturas de ese instante.
3. Solo después pulsa los reset configurados: `%M39` (contador de cajas), `%M40` (cantidad de paros) y `%M43` (tiempo en paro). Cada bit se pone en 1 unos 150 ms y vuelve a 0.
4. Si ese ciclo termina, quita el producto del tablero.

Si el PLC está fuera de línea, no hay lecturas, o está marcada **Simular sin PLC**, no se guarda la fila y no se pulsa nada. La corrida sigue abierta.

Si el guardado de la fila falla, tampoco se pulsa nada y no queda fila.

Si la fila ya se guardó y el PLC no confirma el pulso, la fila se queda. La producción sigue abierta y los contadores no quedan puestos en cero. Al pulsar **Cerrar producción** otra vez no se crea una segunda fila: se reintenta el mismo pulso. Cuando el pulso termina, el producto sale del tablero.

Cerrar el navegador no pone los contadores del PLC en cero y no borra el producto. Los contadores siguen en el PLC hasta un cierre cuyo pulso termina, o hasta que alguien use los botones de reset de abajo.

**Simular sin PLC** muestra un ejemplo. En simulación no se lee el PLC, no se cierra la producción y no se envían pulsos.

GPM guardado es el valor de ese instante, el que se veía al cerrar. No es el promedio de la corrida.

### Los botones de reset

En Ajustes hay tres botones sueltos:

- **Reset contador de cajas** (`%M39`)
- **Reset cantidad de paros** (`%M40`)
- **Reset tiempo en paro** (`%M43`)

Cada uno solo envía su pulso (1 y enseguida 0). No crean una fila de informe y no cierran el producto. No hacen nada si el PLC está fuera de línea o si la simulación está activa.

### Informes

El enlace **Informes** abre `http://127.0.0.1:8080/informes` en la PC del programa, o la misma ruta con la IP desde otra PC.

Se puede filtrar por:

- **Desde** y **Hasta** (cada fecha incluye ese día completo; si se dejan vacías, no limitan).
- **Código de producto**: tiene que coincidir con el código guardado. No distingue mayúsculas. No busca por un trozo del código.
- **Número de PLC**: el número entero guardado en el cierre. Hoy el programa está configurado como PLC 1.

**Filtrar** muestra dos tablas cuando hay filas:

- **Resumen por producto**: cuántos cierres hay de ese código y la suma de las lecturas guardadas en esos cierres. Esa suma de GPM junta los valores del momento de cada cierre. No es un promedio de la corrida.
- **Detalle de cierres**: hora de ingreso, hora en que se inició el reset, número e IP del PLC, código, nombre, descripción, máquina (Encendida o Apagada) y cada variable guardada.

**Descargar CSV** baja `informes.csv` con el mismo filtro. Los decimales van con punto.

Si no hay filas, la pantalla dice: `No hay cierres con ese filtro.`

### Respaldo

Cierre MiniScada y copie `datos\miniscada.db`.

Ese archivo está junto al programa:

- En desarrollo, dentro de la carpeta del proyecto: `MiniScada-v2\datos\miniscada.db`.
- Con el programa empaquetado, en la carpeta del exe: `datos\miniscada.db` al lado de `MiniScada.exe`.

Con el programa abierto la copia puede quedar a medias. Al salir, el programa vuelca el diario y deja el `.db` completo.

En la PC de la línea deje el programa en una carpeta local, por ejemplo `C:\MiniScada`. No deje `datos\miniscada.db` dentro de OneDrive ni de otra carpeta sincronizada.

### Variables que no se ven

El tablero muestra cinco lecturas: Cajas, GPM, Paros, Tiempo total de paro y Tiempo de paro por orden min. Esas dos de tiempo se quedan en rojo.

Hay otras cinco variables preparadas (`v6` a `v10`). Vienen apagadas y no aparecen. Guardar Ajustes no las borra, no quita el producto abierto y no toca la base.

## Parte 2. Técnico

### Carpeta y rama

| Qué | Dónde |
|---|---|
| Esta versión | `C:\Users\billc\OneDrive\Documents\MiniScada-v2` |
| Rama | `v2` |
| Versión anterior | `C:\Users\billc\OneDrive\Documents\MiniScada`, sin cambios de este manual |

v1 sigue en su carpeta. v2 no la reemplaza.

### Arranque en desarrollo

v2 no trae su propio entorno. Se usa el Python del entorno de v1, que ya tiene uvicorn 0.54.0. Hay que estar en la carpeta de v2 para que cargue el `config.json` y el `app` de esta versión.

```powershell
cd C:\Users\billc\OneDrive\Documents\MiniScada-v2
C:\Users\billc\OneDrive\Documents\MiniScada\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8080
```

`0.0.0.0` es el `server.host` de `config.json`. Así la misma PC entra por `http://127.0.0.1:8080` y las demás por la IP. Con `--host 127.0.0.1` solo responde en esa PC.

El exe empaquetado entra por `serve.py` y toma host y puerto de `config.json` (8080). Ese exe lee el `config.json` que está a su lado y escribe `datos\miniscada.db` en esa misma carpeta. La pantalla HTML va dentro del paquete.

La comprobación de esta versión:

```powershell
C:\Users\billc\OneDrive\Documents\MiniScada\.venv\Scripts\python.exe -m app.selftest
```

### config.json

Campos que definen la línea. El proceso los lee al arrancar.

| Campo | En este archivo | Uso |
|---|---|---|
| `plc.number` | `1` | Número que se guarda en cada cierre y que filtra Informes. No abre otro PLC. |
| `plc.host` | `192.168.10.10` | IP del TM221. |
| `plc.port` | `502` | Modbus TCP. |
| `plc.unit_id` | `1` | Unit id. |
| `plc.poll_ms` | `500` | Cada cuánto se lee el tablero. No se guarda un historial de esas lecturas. |
| `plc.word_order` | `CDAB` | Orden de las dos palabras de 32 bits. La palabra baja va en la dirección menor. |
| `server.host` / `server.port` | `0.0.0.0` / `8080` | Dónde escucha el programa. |
| `machine.address` | `105` | Bobina `%M105`. En pantalla: Encendida o Apagada. |

`variables` admite como máximo 10. Cada una lleva:

| Campo | Significado |
|---|---|
| `id` | Identificador. Empieza por letra y sigue con letras, números o `_` (hasta 41 caracteres en total). No se repite. |
| `label` | Texto del tablero y de Informes. |
| `type` | `uint16`, `uint32`, `int32` o `float32`. |
| `address` | Número de `%MW`, `%MD` o `%MF`. Se usa tal cual como registro holding. No es `2 * n`. |
| `enabled` | `false` no se lee y no se muestra. Si falta la clave, se toma como activa. |
| `always_red` | `true` deja el recuadro en rojo, también con el PLC fuera de línea. |

Anchos: `uint16` ocupa 1 registro; `uint32`, `int32` y `float32` ocupan 2. `%MD134` se escribe `"address": 134`, no 268. El programa lee desde ese número.

Las diez de este `config.json`:

| id | Etiqueta | Símbolo | address | type | enabled | always_red |
|---|---|---|---|---:|---|---|---|
| `cajas` | Cajas | `%MD134` | 134 | `int32` | true | false |
| `gpm` | GPM | `%MF128` | 128 | `float32` | true | false |
| `paros` | Paros | `%MW28` | 28 | `uint16` | true | false |
| `tiempo_paro` | Tiempo total de paro | `%MD138` | 138 | `int32` | true | true |
| `ultimo_paro` | Tiempo de paro por orden min | `%MD140` | 140 | `int32` | true | true |
| `v6` … `v10` | Variable 6 … Variable 10 | — | 0 | `int32` | false | false |

`always_red: true` mantiene en rojo **Tiempo total de paro** y **Tiempo de paro por orden min**. El color verde, ámbar o rojo de la meta solo se aplica a GPM, y solo con el PLC en línea. Los umbrales actuales son verde desde 20 y rojo por debajo de 15. Se cambian en Ajustes y se guardan en `thresholds`.

Para mostrar otra variable: con el programa cerrado, ponga en `config.json` la dirección real, el `type` correcto y `"enabled": true`. Luego arranque de nuevo. El proceso no vuelve a leer las variables hasta el siguiente arranque. Si se edita el archivo con el programa abierto y después se pulsa **Guardar** en Ajustes, el proceso reescribe `config.json` con la copia que tenía en memoria y puede descartar ese cambio. **Guardar** solo actualiza umbrales, `stop_gap_seconds`, `demo` y `show_promedio`. La pantalla actual envía `show_promedio` en false y no muestra un promedio de turno.

Los pulsos de cierre salen de `resets`, no de `variables`: `%M39`, `%M40` y `%M43`, en ese orden.

### Base de datos

Un archivo SQLite, modo WAL (`PRAGMA journal_mode=WAL`):

`datos\miniscada.db`

junto al programa (carpeta del proyecto en desarrollo, carpeta del exe empaquetado). Al cerrar el proceso se ejecuta `PRAGMA wal_checkpoint(TRUNCATE)`. Mientras corre pueden aparecer `miniscada.db-wal` y `miniscada.db-shm`. Por eso el respaldo se hace con el programa cerrado.

Todo el SQL de la aplicación está en `app/repository.py`. Las pantallas no importan `sqlite3`. Un cambio posterior a SQL Server Express sería sustituir ese módulo. Los datos de esta versión siguen en este archivo SQLite. No hay migración hecha.

Tablas que crea el programa:

**`open_run`** — una sola corrida, `id` fijo en 1.

| Columna | Contenido |
|---|---|
| `id` | Siempre 1. |
| `code` | Código. |
| `name` | Nombre. Puede ir vacío. |
| `description` | Descripción. Puede ir vacía. |
| `started_at` | Hora local `AAAA-MM-DDTHH:MM:SS` al iniciar. |
| `close_id` | Vacío hasta que el cierre inserta la fila. Si el pulso falla, apunta a esa fila para no insertar otra. |

**`production_close`** — un cierre por fila. `id` autoincrementado.

| Columna | Contenido |
|---|---|
| `id` | Identificador de la fila. |
| `plc_number` | `plc.number` del momento del cierre. |
| `plc_ip` | `plc.host`. |
| `entered_at` | Hora local del insert. |
| `reset_at` | Hora local en que se iba a iniciar el pulso. Se escribe antes de que el PLC confirme. Vacío si el insert ocurrió y todavía no se marcó el reset. |
| `product_code` | Código de la corrida. |
| `product_name` | Nombre. |
| `product_description` | Descripción. |
| `machine_on` | `1` encendida, `0` apagada, NULL si no había lectura. |
| `variables_json` | Lista JSON de las variables habilitadas en ese instante. |

Índices: `ix_close_entered` (`entered_at`), `ix_close_product` (`product_code`), `ix_close_plc` (`plc_number`). SQLite añade `sqlite_sequence` por el `AUTOINCREMENT`. No es una tabla de la aplicación.

Cada elemento de `variables_json` guarda estas claves, y no otras:

```json
{"id": "gpm", "label": "GPM", "type": "float32", "value": 170.0}
```

`value` es el número leído al cerrar, o `null` si no era un entero o un real finito. GPM entra como ese real. No se promedia la corrida. Las variables con `enabled: false` no entran en la lista.

El filtro de `/api/reports` y del CSV usa `entered_at >= desde T00:00:00` y `entered_at < (hasta + 1 día) T00:00:00`, `product_code` igual sin distinguir mayúsculas, y `plc_number` igual al entero. El resultado va ordenado por `entered_at`, `id`.

El CSV se arma en `repository.py`. Columnas fijas: `numero_plc`, `ip_plc`, `ingresado`, `reset`, `codigo`, `nombre`, `descripcion`, `maquina`. Después, una columna por cada `label` presente. `maquina` sale como `Encendida`, `Apagada` o vacío.

La suma del resumen recorre `variables` y acumula `value` cuando es numérico. En `float32` redondea el total a un decimal. Por eso el total de GPM es la suma de las lecturas de cierre, no un promedio.

### Qué no trae esta versión

- **Segundo proceso de PLC.** Hay un solo `Poller` y un solo `plc.host`. `plc.number` solo etiqueta la fila.
- **Historial cada 500 ms.** `poll_ms` es el periodo de lectura del tablero. No hay tabla de muestras. Solo se escribe una fila al insertar el cierre.
- **Contraseñas.** Las rutas del tablero, el cierre, los reset y los informes no piden usuario.
- **Direcciones por producto.** El mapa Modbus es el de `config.json` para cualquier código.
- **Informes PDF.** La exportación es el CSV de `/api/reports.csv`.
