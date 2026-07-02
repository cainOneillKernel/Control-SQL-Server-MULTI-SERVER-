import os
import json
from utils.connection_bd import obtener_engine_sede
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import pandas as pd
from sqlalchemy import text 
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

load_dotenv()

console = Console()
print_lock = Lock()

MI_QUERY = """  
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

def consultar_sede_reporte(config):
    nombre_original = config['TIENDA']
    status_auditoria = {"TIENDA": nombre_original, "ESTADO": "Desconocido", "REGISTROS": 0}    

    try:
        engine = obtener_engine_sede(config)

        with engine.connect() as connection:
            result = connection.execute(text(MI_QUERY))
            df = pd.DataFrame(result.fetchall(), columns=result.keys())
            
            if not df.empty:
                df.insert(0, 'TIENDA_ORIGEN', nombre_original)
                status_auditoria["ESTADO"] = "OK"
                status_auditoria["REGISTROS"] = len(df)
                with print_lock:
                    console.print(f"[green]✔[/green] {nombre_original:<15}: [bold cyan]OK ({len(df)} reg.)[/bold cyan]")
                return df, status_auditoria
            else:
                status_auditoria["ESTADO"] = "SIN REGISTROS"
                with print_lock:
                    console.print(f"[yellow]⚠[/yellow] {nombre_original:<15}: [yellow]Sin registros[/yellow]")
                return None, status_auditoria
                
    except Exception as e:
        error_msg = str(e).split(']')[-1].strip() if ']' in str(e) else str(e)[:50]
        if "login failed" in str(e).lower():
            status_auditoria["ESTADO"] = "ERROR AUTH"
        elif "timeout" in str(e).lower() or "can't open lib" in str(e).lower():
            status_auditoria["ESTADO"] = "SIN CONEXION"
        else:
            status_auditoria["ESTADO"] = f"ERROR SQL ({error_msg[:20]})"
            
        with print_lock:
            console.print(f"[red]✘[/red] {nombre_original:<15}: [bold red]{status_auditoria['ESTADO']}[/bold red]")
        return None, status_auditoria

def main():
    console.clear()
    console.print(Panel.fit(
        " 🐙 EXPORTADOR MULTI-SERVER A EXCEL 📑", 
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

    console.print(f"[bold white]Extrayendo datos de [cyan]{len(server_list)}[/cyan] servidores en paralelo...[/bold white]\n")

    dfs_recolectados = []
    auditoria_reporte = []

    # Uso de hilos concurrentes para agilizar el reporte analítico
    with ThreadPoolExecutor(max_workers=10) as executor:
        resultados = list(executor.map(consultar_sede_reporte, server_list))

    for df, aud in resultados:
        auditoria_reporte.append(aud)
        if df is not None:
            dfs_recolectados.append(df)

    archivo_excel = "Reporte_Consolidado.xlsx"

    with pd.ExcelWriter(archivo_excel, engine='openpyxl') as writer:
        if dfs_recolectados:
            df_final = pd.concat(dfs_recolectados, ignore_index=True)
            df_final.to_excel(writer, sheet_name='Datos', index=False)
            console.print(f"\n[bold green]✔ Data extraída exitosamente.[/bold green]")
        else:
            pd.DataFrame(columns=['INFO']).to_excel(writer, sheet_name='Datos', index=False)
            console.print(f"\n[bold red]⚠ Ningún servidor retornó datos válidos para la pestaña 'Datos'.[/bold red]")

        df_auditoria = pd.DataFrame(auditoria_reporte)
        df_auditoria.to_excel(writer, sheet_name='Resumen_Sedes', index=False)

    console.print(Panel(
        f"[bold white]PROCESO FINALIZADO CON ÉXITO[/bold white]\n"
        f"[bold cyan]Archivo generado:[/bold cyan] {archivo_excel}\n"
        f"[dim]Pestañas: 'Datos' (Data pura de sedes) | 'Resumen_Sedes' (Auditoría de red)[/dim]",
        border_style="green",
        title="[bold green] Archivo Guardado [/bold green]"
    ))

if __name__ == "__main__":
    main()