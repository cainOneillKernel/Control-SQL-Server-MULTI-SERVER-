# 📊 CONTROL DE BASE DE DATOS MULTI-SERVER 🐙

Este proyecto es un ecosistema de automatización en Python diseñado para administrar y ejecutar acciones SQL de forma simultánea y eficiente en múltiples servidores remotos de SQL Server. Utiliza hilos en paralelo para reducir los tiempos de espera drásticamente.

## 🏗️ Arquitectura del Proyecto

El sistema está segregado por módulos especializados según la acción requerida, compartiendo un núcleo centralizado de conexiones:

* **`utils/connection_bd.py` (Núcleo):** Centraliza la lógica de conexión y cadenas ODBC. Aplica reglas de negocio estrictas inyectando la base de datos correspondiente si la sucursal lo requiere (`CENTRAL` o `IMPORTADORA`).
* **`general_query.py`:** Ejecuta consultas `SELECT` en paralelo y consolida los resultados directamente en una tabla dinámica y limpia en la terminal.
* **`query_excel.py`:** Ejecuta consultas de extracción de datos en paralelo y genera un archivo Excel estructurado en dos pestañas (`Datos` para la data pura y `Resumen_Sedes` para auditoría de conectividad).

---
## 🚀 Características Clave

* **Consultas Concurrentes:** Implementa `ThreadPoolExecutor` para procesar múltiples servidores a la vez, evitando el cuello de botella secuencial.
* **Agnóstico al Query:** La visualización en consola y la exportación a Excel se adaptan automáticamente a las columnas devueltas por cualquier consulta SQL de manera dinámica.
* **Manejo de Errores Silencioso pero Informativo:** Muestra fallos de red o credenciales en la consola sin detener la ejecución de las demás sedes.
* **Arquitectura DRY (Don't Repeat Yourself):** Las credenciales y drivers se administran en un solo lugar, permitiendo que los scripts de acción se enfoquen solo en la transacción.

---
## 📋 Requisitos del Sistema

Antes de correr el proyecto en mi entorno local (Ubuntu), es necesario contar con el administrador ODBC y el driver oficial de Microsoft:

```bash
# 1. Instalar el administrador ODBC del sistema
sudo apt update && sudo apt install -y unixodbc unixodbc-dev

# 2. Instalar el Driver 17 de Microsoft para SQL Server (con llaves GPG válidas)
curl -fsSL [https://packages.microsoft.com/keys/microsoft.asc](https://packages.microsoft.com/keys/microsoft.asc) | sudo gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg
echo "deb [arch=amd64,arm64,armhf signed-by=/usr/share/keyrings/microsoft-prod.gpg] [https://packages.microsoft.com/ubuntu/24.04/prod](https://packages.microsoft.com/ubuntu/24.04/prod) noble main" | sudo tee /etc/apt/sources.list.d/mssql-release.list
sudo apt update
sudo ACCEPT_EULA=Y apt-get install -y msodbcsql17
```
---
## 🔒 Configuración del Entorno (.env)

Para que el proyecto funcione, requiere que las conexiones estén declaradas en la raíz dentro de una variable estructurada como un arreglo JSON aplanado en una sola línea y envuelto en comillas simples ('). Esto evita que caracteres especiales en las contraseñas rompan la terminal:

* **SERVER_LIST_JSON**=`'[{"TIENDA":"EJEMPLO1", "SERVER":"10.0.0.1", "user":"sa", "password":"password", "DRIVER":"ODBC Driver 17 for SQL Server"}]'`