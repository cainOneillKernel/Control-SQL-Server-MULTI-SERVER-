import os
import json
import re
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import pandas as pd
from sqlalchemy import text
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from utils.connection_bd import obtener_engine_sede

load_dotenv()

console = Console()
print_lock = Lock()

MI_QUERY = """ 
UPDATE vad10..MA_PRODUCTOS
SET n_Precio1 = 3
WHERE c_Codigo = 'CCCC00000007';
"""

def generar_query_auditoria(query_update):
    """
    Parsea dinámicamente el query UPDATE para extraer SOLO las columnas 
    afectadas en el SET y la columna de condición del WHERE, evitando el SELECT *.
    """
    try:
        table_match = re.search(r"UPDATE\s+([\w\.\d]+)", query_update, re.IGNORECASE)
        if not table_match:
            return None
        tabla = table_match.group(1)

        where_match = re.search(r"WHERE(.*)", query_update, re.IGNORECASE | re.DOTALL)
        where_clause = where_match.group(0) if where_match else ""

        set_match = re.search(r"SET\s+(.*?)\s+WHERE", query_update, re.IGNORECASE | re.DOTALL)
        columnas_set = []
        if set_match:
            columnas_set = re.findall(r"([\w_]+)\s*=", set_match.group(1))

        columnas_where = re.findall(r"([\w_]+)\s*(?:=|IN|LIKE|NOT\s+LIKE|<|>|<=|>=)", where_clause, re.IGNORECASE)

        columnas_finales = sorted(list(set([col.strip() for col in (columnas_set + columnas_where) if col.strip()])))

        str_columnas = ", ".join(columnas_finales) if columnas_finales else "*"

        select_query = f"SELECT {str_columnas} FROM {tabla} {where_clause};"
        return select_query
    except Exception:
        return None

def registrar_log(nombre_tienda, df_antes, df_despues):
    """Guarda el histórico pre y post-cambio respetando el formato visual del backup."""
    os.makedirs("updates", exist_ok=True)
    fecha_hoy = datetime.now().strftime("%Y-%m-%d")
    archivo_log = f"updates/log_{fecha_hoy}.txt"
    linea_div = "=" * 50 + "|"
    sub_div = "-" * 50 + "|"

    with open(archivo_log, "a", encoding="utf-8") as f:
        f.write(f"\n{linea_div}\n")
        f.write(f"[{fecha_hoy}] TIENDA:{nombre_tienda.upper().strip()}\n")
        f.write(f"{linea_div}\n")
        f.write("antes\n")
        f.write(df_antes.to_string(index=False))
        f.write(f"\n{sub_div}\n")
        f.write("DESPUES\n")
        f.write(df_despues.to_string(index=False))
        f.write(f"\n{linea_div}\n\n")

def procesar_tienda(config):
    nombre = config['TIENDA']
    query_audit = generar_query_auditoria(MI_QUERY)

    if not query_audit:
        with print_lock:
            console.print(f"[red]✘[/red] {nombre:<18}: [bold red]Error al parsear estructura del query[/bold red]")
        return

    try:
        engine = obtener_engine_sede(config)

        with engine.begin() as conn:
            # 1. Tomar foto del estado inicial 
            df_antes = pd.read_sql(text(query_audit), conn)
            
            if df_antes.empty:
                with print_lock:
                    console.print(f"[yellow]⚠[/yellow] {nombre:<18}: [bold yellow]0 filas afectadas (No se hallaron registros ⚠)[/bold yellow]")
                return

            # 2. Ejecutar la actualización masiva
            resultado = conn.execute(text(MI_QUERY))
            filas_afectadas = resultado.rowcount
            
            # 3. Tomar foto del estado final tras el cambio
            df_despues = pd.read_sql(text(query_audit), conn)
            
            # 4. Generar el archivo de auditoría física
            registrar_log(nombre, df_antes, df_despues)
            
            with print_lock:
                console.print(f"[green]✔[/green] {nombre:<18}: [bold cyan]{filas_afectadas} filas modificadas (Log ✔)[/bold cyan]")

    except Exception as e:
        error_msg = str(e).split(']')[-1].strip() if ']' in str(e) else str(e)[:40]
        with print_lock:
            console.print(f"[red]✘[/red] {nombre:<18}: [bold red]FALLO DE EJECUCIÓN[/bold red] [dim]({error_msg})[/dim]")

def main():
    console.clear()
    console.print(Panel.fit(
        " 💽 TRANSACCIONES UPDATE MASIVAS 🐙 ",  
        style="bold magenta", 
        border_style="bright_blue"
    ))

    server_list_raw = os.getenv("SERVER_LIST_JSON")
    if not server_list_raw:
        console.print("[bold red]❌ Error: Falta definir SERVER_LIST_JSON en el archivo .env[/bold red]")
        return

    try:
        server_list = json.loads(server_list_raw)
    except json.JSONDecodeError as e:
        console.print(f"[bold red]❌ Error al parsear el JSON de servidores:[/bold red] {e}")
        return

    console.print(f"[bold white]Ejecutando transacciones en paralelo en [cyan]{len(server_list)}[/cyan] sedes...[/bold white]\n")

    with ThreadPoolExecutor(max_workers=10) as executor:
        executor.map(procesar_tienda, server_list)

    console.print(Panel(
        f"[bold green]PROCESO DE ESCRITURA CONCLUIDO[/bold green]\n"
        f"[bold white]Mini-backups de auditoría en:[/bold white] updates/log...txt",
        border_style="bright_blue"
    ))

if __name__ == "__main__":
    main()