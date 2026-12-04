# UNIVALLE | Flask · Caso 3

Ejecutar únicamente en el equipo de Liz. Se reutilizan las bases, los enlaces y las tablas actuales. No se crea ni elimina ningún dato al iniciar Flask. Las únicas escrituras de la interfaz son altas de inscripciones en el nodo elegido.

## 1. Antes de iniciar

- Radmin VPN activo en los tres equipos. SQL Server 1433 en Liz, Yamil y Alberth; PostgreSQL 5432 en Alberth. Mantener ambos motores de Alberth activos para demostrar ambos escenarios.
- SQL Server: `academica_hom` en los tres y `academica_het` en Liz y Yamil. PostgreSQL: `academica_het` en Alberth.
- Tablas académicas, inscripción, calificación y campus en cada nodo; contacto y referencia administrativa en Liz; financiero en Yamil (en ambos escenarios).
- Liz: enlaces `LPZ`, `SCZ_SQL`, `SCZ_PG` y las seis vistas centrales en cada base. Los archivos `sql/vistas_hom_Liz.sql` y `sql/vistas_het_Liz.sql` crean o actualizan estas vistas; no recrean tablas. Ejecutarlos como administrador en Liz si falta alguna vista. En especial, la versión homogénea anterior a la separación de contacto y finanzas no sirve para esta aplicación.
- Cuenta `academica_app` (o la cuenta configurada en .env): SELECT sobre los objetos y permiso INSERT sobre inscripción. `sql/permisos_sqlserver.sql` y `sql/permisos_postgres.sql` ayudan a ajustar los permisos para la cuenta prevista, sin conceder sysadmin. No copiar las claves a documentos compartidos.
- **Importante:** un enlace que funciona con adminliz puede fallar con academica_app. En SSMS de Liz, Objetos de servidor > Servidores vinculados > LPZ/SCZ_SQL/SCZ_PG > Propiedades > Seguridad, añadir (si falta) una asignación de inicio de sesión local `academica_app`, desmarcar la suplantación y configurar el usuario remoto `academica_app` y su contraseña real de destino. No eliminar los mapeos existentes de administrador. Repetir en los tres enlaces; no usar acceso global para todos los logins.
- Conectar en SSMS de Liz mediante autenticación SQL Server, usuario academica_app, y ejecutar `sql/diagnostico_Liz.sql`. Las vistas deben responder con esa cuenta. Si SQL_USER es otro usuario, adaptar permisos y mapeos.

## 2. Instalar en Liz

Instalar Python 3.11 o 3.12 de 64 bits y Microsoft ODBC Driver 18 for SQL Server. El controlador OLE DB 19 del enlace no sustituye el ODBC 18 de Python. Si falta: https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server

Descomprimir el ZIP, abrir la carpeta UNIVALLE_Flask en VS Code y ejecutar PowerShell en esa carpeta:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
notepad .env
```

Completar APP_SECRET con el valor aleatorio, y CBB_PASSWORD, LPZ_PASSWORD, SCZ_SQL_PASSWORD, PG_PASSWORD con las cuatro contraseñas de gestor. IP y puerto ya configurados. Si una contraseña contiene caracteres especiales, usar comillas en .env según python-dotenv. No subir .env a Git. Verificar driver:

```powershell
.\.venv\Scripts\python.exe -c "import pyodbc; print(pyodbc.drivers())"
.\.venv\Scripts\python.exe app.py
```

Abrir http://127.0.0.1:5000 en Liz. La app escucha solo en localhost intencionalmente, sin login web (uso local de laboratorio). No exponerla a Internet ni a otros equipos sin incorporar autenticación y controles. Ctrl+C detiene el servidor. `SQL_TRUST_CERT=yes` y `PG_SSLMODE=prefer` son excepciones del laboratorio; no validan la identidad del servidor en todas las conexiones.

## 3. Demostración

1. Elegir Homogénea, después Heterogénea. Verificar motores y estado de las tres lecturas locales.
2. Mostrar inscripciones y calificaciones (horizontal y derivada), contacto y finanzas (vertical), estudiante completo (híbrida) y réplicas.
3. Revisar comprobaciones. La completitud de la carga inicial verifica los 15 IDs originales; la reconstrucción compara contenido y multiplicidad con las tablas físicas actuales. La referencia administrativa se compara aparte y puede diferir si hubo modificaciones legítimas. No supone que la referencia esté sincronizada. Si faltan lecturas se informa y no se ejecutan las comprobaciones globales.
4. En heterogénea, elegir Santa Cruz, un ID libre (ejemplo 3008, comprobar que no exista), estudiante 3002, asignatura Seguridad de Redes, gestión 2026-2. Al guardar se confirma una transacción local en PostgreSQL; la página vuelve a consultar las vistas SQL Server. Verificar en pgAdmin: `SELECT * FROM public.inscripcion WHERE id_inscripcion=3008;`. Si ya existe 3008 elegir otro ID libre del rango 3000–3999. No hace falta crear una calificación para una inscripción nueva.
5. Repetir en otros nodos, con sus IDs libres. No hay transacción distribuida atómica; las lecturas independientes tampoco forman una instantánea común. Evitar escrituras concurrentes mientras se comparan resultados.

Con la carga prevista: 15 estudiantes, 15 reconstruidos, 15 notas y 9 filas de catálogos; inscripciones 15 iniciales más las nuevas (17 en heterogénea si completaron Cochabamba y conservaron 3006 y 3007). La app lee los valores reales, no fuerza cantidades.

## 4. Diagnóstico

- `Login failed`: revisar login, contraseña, usuario de base y modo mixto. Si ocurre solo en vistas globales revisar asignaciones del Linked Server.
- `Invalid object name`: revisar la base elegida y si existen fragmentos/vistas. No recrear tablas con datos existentes.
- `IM002`: instalar ODBC Driver 18 de la arquitectura correcta o indicar nombre exacto en SQL_DRIVER.
- Fallo de puerto: Test-NetConnection desde Liz a las IP respectivas, 1433 o 5432; revisar Radmin y firewall.
- Si falla una vista, otras lecturas disponibles siguen visibles con aviso. Consultar terminal de Liz para el error de diagnóstico. No compartir trazas que contengan credenciales.
- La aplicación no registra estudiantes ni actualiza finanzas; el alta implementada es inscripción, de una sola sede.

## 5. Modo degradado (prueba de caída)

Esta versión conserva las vistas SQL Server como fuente normal. Lee los nodos en paralelo con una conexión por nodo. Si una lectura local falla, omite las vistas que dependen de ese nodo y combina únicamente los fragmentos físicos accesibles, identificados como PARCIAL. Si falla una vista global con todos los nodos accesibles, evita repetir el mismo grupo de vistas y etiqueta la alternativa como lectura física, no como resultado central. No reconstruye el estudiante completo por Python; esa sección queda no disponible. La vista administrativa vertical se puede consultar si Liz y Yamil responden, aun si Santa Cruz cae. No se aprueban ni reprueban las comprobaciones globales en modo degradado. Las inserciones siguen disponibles en los nodos con lectura confirmada (el servidor valida y confirma o informa el fallo real). No existe failover ni sincronización automática.

Prueba: con los tres nodos activos abrir cada escenario; desconectar Radmin en Santa Cruz; actualizar; comprobar datos parciales, vista vertical y aviso; reconectar y actualizar; repetir con La Paz. Registrar tiempos reales de la interfaz, filas y estado. No desconectar Liz para esta prueba: si Flask o el servidor central se apagan, las vistas no están disponibles. Si cae únicamente la VPN de Liz, el acceso a SQL Server local puede depender de CBB_HOST; para ejecutar Flask en Liz se puede usar CBB_HOST=127.0.0.1 si TCP 1433 escucha localmente. No sustituir .env al actualizar. Los tiempos de espera no garantizan una duración máxima de toda la solicitud. Sin pruebas contra servidores reales.
