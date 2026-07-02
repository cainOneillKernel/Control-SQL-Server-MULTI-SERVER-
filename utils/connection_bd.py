import urllib.parse
from sqlalchemy import create_engine

def obtener_engine_sede(config):
    nombre_normalizado = config['TIENDA'].upper().strip()
    # Regla de negocio unificada para bases de datos fijas
    if nombre_normalizado == "CENTRAL":
        db_param = "DATABASE=VAD10;"
    elif nombre_normalizado == "IMPORTADORA":
        db_param = "DATABASE=VAD10_IMP;"
    else:
        db_param = ""

    # Construcción estándar y segura de la cadena ODBC
    conn_str = (
        f"DRIVER={config['DRIVER']};"
        f"SERVER={config['SERVER']};"
        f"{db_param}"
        f"UID={config['user']};"
        f"PWD={config['password']};"
        "TrustServerCertificate=yes;"
        "ConnectTimeout=4;"
    )

    quoted_conn_str = urllib.parse.quote_plus(conn_str)
    
    return create_engine(
        f"mssql+pyodbc:///?odbc_connect={quoted_conn_str}", 
        pool_reset_on_return=None
    )