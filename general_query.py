import os
import json
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv  
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.live import Live

load_dotenv()

console = Console()
print_lock = Lock()

SQL_QUERY = """
SELECT 
    c_Codigo,
    n_Precio1,
    n_Precio2,
    n_Precio3,
    n_Impuesto1
FROM
    VAD10..MA_PRODUCTOS 
WHERE 
    c_Codigo IN ('700000001853', '700000001848');
"""

def consultar_sede(config):
    nombre = config['TIENDA'].upper().strip() 
    
    if nombre == "CENTRAL":
        db_param = "DATABASE=VAD10;"
    elif nombre == "IMPORTADORA":
        db_param = "DATABASE=VAD10_IMP;"
    else:
        db_param = "" 

    conn_str = (
        f"DRIVER={config['DRIVER']};"
        f"SERVER={config['SERVER']};"
        f"{db_param}"  
        f"UID={config['user']};"
        f"PWD={config['password']};"
        "TrustServerCertificate=yes;"
        "ConnectTimeout=4;"
    )

    try:
        quoted_conn_str = urllib.parse.quote_plus(conn_str)
        engine = create_engine(
            f"mssql+pyodbc:///?odbc_connect={quoted_conn_str}",
            pool_reset_on_return=None
        )

        with engine.connect() as connection:
            result = connection.execute(text(SQL_QUERY))
            df = pd.DataFrame(result.fetchall(), columns=result.keys())
            
            if not df.empty:
                df.insert(0, 'TIENDA', config['TIENDA']) 
                with print_lock:
                    console.print(f"[green]✔[/green] {config['TIENDA']:<15}: [bold cyan]{len(df)} registros encontrados.[/bold cyan]")
                return df
            else:
                with print_lock:
                    console.print(f"[yellow]⚠[/yellow] {config['TIENDA']:<15}: [yellow]Sin registros coincidentes.[/yellow]")
                return None
                
    except Exception as e:
        error_msg = str(e).split(']')[-1].strip() if ']' in str(e) else str(e)[:60]
        with print_lock:
            console.print(f"[red]✘[/red] {config['TIENDA']:<15}: [bold red]Fallo de Conexión[/bold red] [dim]({error_msg})[/dim]")
        return None

def main():
    console.clear()
    
    console.print(Panel.fit(
        " 📊 SELECT GENERAL MULTI-SERVER 🐙",
        style="bold cyan", 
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

    console.print(f"[bold white]Iniciando consultas en paralelo a [magenta]{len(server_list)}[/magenta] sedes...[/bold white]\n")

    with ThreadPoolExecutor(max_workers=10) as executor:
        resultados = list(executor.map(consultar_sede, server_list))

    all_data = [r for r in resultados if r is not None]

    if all_data:
        # Concatenar todos los DataFrames recolectados
        final_df = pd.concat(all_data, ignore_index=True)
        
        # Creación visual de la tabla adaptada a fondos oscuros
        tabla_visual = Table(
            title="\n[bold reverse white] DATA CONSOLIDADA [/bold reverse white]", 
            show_header=True, 
            header_style="bold white on blue", 
            border_style="bright_blue",
            row_styles=["none", "dim"],
            box=rich.table.box.ROUNDED
        )

        # 1. AGREGAR COLUMNAS DINÁMICAMENTE
        for col in final_df.columns:
            if col == 'TIENDA':
                tabla_visual.add_column(col, style="bold magenta", justify="left")
            else:
                tabla_visual.add_column(col, justify="left")

        # 2. AGREGAR FILAS DINÁMICAMENTE
        for fila in final_df.astype(str).values:
            tabla_visual.add_row(*fila)

        console.print("\n", tabla_visual)
    else:
        console.print("\n[bold red]❌ Proceso terminado: Ningún servidor retornó datos válidos.[/bold red]")

if __name__ == "__main__":
    import rich.table 
    main()