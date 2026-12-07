import psycopg2

conn = psycopg2.connect(
    dbname='laboratorio_dw',
    user='postgres',
    password='56t78.89H',
    host='localhost',
    port=5432
)
cur = conn.cursor()

cur.execute("""
UPDATE dw.dim_insumo 
SET protocolo_iso17025 = 'USO CONFORME (ISO 17025 §6.4.1): Insumo vigente. Mantener en condiciones controladas de almacenamiento según ficha técnica y registrar en bitácora analítica.'
WHERE estado_caducidad = 'VIGENTE';
""")
conn.commit()

cur.execute("SELECT estado_caducidad, count(*), min(protocolo_iso17025) FROM dw.dim_insumo GROUP BY estado_caducidad;")
for row in cur.fetchall():
    print(row[0], row[1], "-->", row[2][:50])

conn.close()
