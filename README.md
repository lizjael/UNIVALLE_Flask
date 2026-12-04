# UNIVALLE | Flask · Caso 3

Ejecutar en el equipo de Liz. La aplicación reutiliza las bases, los enlaces y las tablas actuales. Desde el panel se pueden consultar, registrar, editar y eliminar estudiantes, inscripciones y calificaciones en ambos escenarios.

## 1. Antes de iniciar

- Radmin VPN activo en los tres equipos. SQL Server 1433 en Liz, Yamil y Alberth; PostgreSQL 5432 en Alberth. Mantener ambos motores de Alberth activos para demostrar ambos escenarios.
- SQL Server: `academica_hom` en los tres y `academica_het` en Liz y Yamil. PostgreSQL: `academica_het` en Alberth.
- Tablas académicas, inscripción, calificación y campus en cada nodo; contacto y referencia administrativa en Liz; financiero en Yamil (en ambos escenarios).
- Liz: enlaces `LPZ`, `SCZ_SQL`, `SCZ_PG` y las seis vistas centrales en cada base. Los archivos `sql/vistas_hom_Liz.sql` y `sql/vistas_het_Liz.sql` crean o actualizan estas vistas; no recrean tablas. Ejecutarlos como administrador en Liz si falta alguna vista. En especial, la versión homogénea anterior a la separación de contacto y finanzas no sirve para esta aplicación.
- Cuenta `academica_app` (o la cuenta configurada en `.env`): además de los permisos de lectura, necesita `INSERT`, `UPDATE` y `DELETE` sobre `estudiante_academico`, `inscripcion` y `calificacion` en cada nodo. Aplicar también esos tres permisos sobre `estudiante_contacto` en Liz y sobre `estudiante_financiero` en Yamil, en ambas bases. Los archivos `sql/permisos_sqlserver.sql` y `sql/permisos_postgres.sql` incluyen los permisos y las indicaciones por sede. Si la cuenta ya tiene los permisos, puede usar el CRUD directamente.
- **Importante:** un enlace que funciona con adminliz puede fallar con academica_app. En SSMS de Liz, Objetos de servidor > Servidores vinculados > LPZ/SCZ_SQL/SCZ_PG > Propiedades > Seguridad, añadir (si falta) una asignación de inicio de sesión local `academica_app`, desmarcar la suplantación y configurar el usuario remoto `academica_app` y su contraseña real de destino. No eliminar los mapeos existentes de administrador. Repetir en los tres enlaces; no usar acceso global para todos los logins.
- Conectar en SSMS de Liz mediante autenticación SQL Server, usuario academica_app, y ejecutar `sql/diagnostico_Liz.sql`. Las vistas deben responder con esa cuenta. Si SQL_USER es otro usuario, adaptar permisos y mapeos.

## 2. Instalar en Liz

Usar Python 3.11 o 3.12 de 64 bits y el controlador ODBC indicado en `SQL_DRIVER` del `.env` existente. En Liz se conserva la configuración de ODBC Driver 11 for SQL Server. El proveedor OLE DB de un servidor vinculado es independiente del controlador que usa Python.

Descomprimir el ZIP, abrir la carpeta UNIVALLE_Flask en VS Code y ejecutar PowerShell en esa carpeta:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
notepad .env
```

En instalaciones nuevas, completar APP_SECRET y las claves de los gestores en `.env`. En Liz, iniciar con el archivo que ya se usa para la aplicación. Para consultar los controladores instalados y arrancar Flask:

```powershell
.\.venv\Scripts\python.exe -c "import pyodbc; print(pyodbc.drivers())"
.\.venv\Scripts\python.exe app.py
```

Abrir http://127.0.0.1:5000 en Liz. La app escucha solo en localhost intencionalmente, sin login web (uso local de laboratorio). No exponerla a Internet ni a otros equipos sin incorporar autenticación y controles. Ctrl+C detiene el servidor. `SQL_TRUST_CERT=yes` y `PG_SSLMODE=prefer` son excepciones del laboratorio; no validan la identidad del servidor en todas las conexiones.

## 3. Demostración

1. Elegir Homogénea, después Heterogénea. Verificar motores y estado de las tres lecturas locales.
2. Mostrar inscripciones y calificaciones (horizontal y derivada), contacto y finanzas (vertical), estudiante completo (híbrida) y réplicas.
3. Abrir **Completitud y disyunción**. La completitud compara las claves actuales, su multiplicidad y los fragmentos verticales. La disyunción muestra IDs duplicados, filas en un campus incorrecto y atributos compartidos entre contacto y finanzas. El apartado histórico de la carga de 15 puede mostrar diferencias tras una baja o una edición legítima. Las comprobaciones globales requieren las lecturas de los tres nodos y las vistas centrales.
4. En **Estudiantes**, elegir un campus e indicar un ID libre en su rango (1000–1999, 2000–2999 o 3000–3999). El formulario guarda los datos académicos en el campus, el contacto en Liz y las finanzas en Yamil. El ID y su campus quedan fijos. Para editar o eliminar, usar las acciones de la fila correspondiente.
5. En **Inscripciones**, crear una inscripción con un ID libre y un estudiante del mismo campus. En **Calificaciones**, elegir ese campus, indicar el ID de la inscripción y registrar una nota entre 0 y 100. Una inscripción puede quedar pendiente de nota. El CRUD escribe directamente en el gestor del nodo y el panel vuelve a leer las vistas centrales. Para borrar los datos de una prueba, eliminar primero la calificación, luego la inscripción y por último el estudiante.
6. Para una operación de estudiante se coordinan confirmaciones locales. Si falla una confirmación, la aplicación comprueba los fragmentos y trata de restaurar el estado previo cuando corresponde. Si el estado no se puede verificar, la interfaz identifica los fragmentos que deben revisarse antes de repetir la operación. Para una comprobación global, actualizar la página una vez terminadas las escrituras en los nodos.

Con la carga prevista: 15 estudiantes, 15 reconstruidos, 15 notas y 9 filas de catálogos; inscripciones 15 iniciales más las nuevas (17 en heterogénea si completaron Cochabamba y conservaron 3006 y 3007). La app lee los valores reales, no fuerza cantidades.

## 4. Diagnóstico

- `Login failed`: revisar login, contraseña, usuario de base y modo mixto. Si ocurre solo en vistas globales revisar asignaciones del Linked Server.
- `Invalid object name`: revisar la base elegida y si existen fragmentos/vistas. No recrear tablas con datos existentes.
- `IM002`: verificar que el controlador indicado en `SQL_DRIVER` aparece en la lista del Python que ejecuta la aplicación.
- Fallo de puerto: Test-NetConnection desde Liz a las IP respectivas, 1433 o 5432; revisar Radmin y firewall.
- Si falla una vista, otras lecturas disponibles siguen visibles con aviso. Consultar terminal de Liz para el error de diagnóstico. No compartir trazas que contengan credenciales.

## 5. Modo degradado (prueba de caída)

Esta versión conserva las vistas SQL Server como fuente normal. Lee los nodos en paralelo con una conexión por nodo. Si una lectura local falla, omite las vistas que dependen de ese nodo y combina los fragmentos físicos accesibles, identificados como PARCIAL. Si falla una vista global con todos los nodos accesibles, la alternativa se etiqueta como lectura física. La vista administrativa vertical se puede consultar si Liz y Yamil responden, aun si Santa Cruz cae. Las comprobaciones globales quedan sin evaluar en modo degradado. Las inscripciones y calificaciones se gestionan en su nodo. Para gestionar estudiantes se requiere también acceso a Liz y Yamil.

Prueba: con los tres nodos activos abrir cada escenario; desconectar Radmin en Santa Cruz; actualizar; comprobar datos parciales, vista vertical y aviso; reconectar y actualizar; repetir con La Paz. Registrar tiempos reales de la interfaz, filas y estado. No desconectar Liz para esta prueba: si Flask o el servidor central se apagan, las vistas no están disponibles. Si cae únicamente la VPN de Liz, el acceso a SQL Server local puede depender de CBB_HOST; para ejecutar Flask en Liz se puede usar CBB_HOST=127.0.0.1 si TCP 1433 escucha localmente. No sustituir .env al actualizar. Los tiempos de espera no garantizan una duración máxima de toda la solicitud. Sin pruebas contra servidores reales.
