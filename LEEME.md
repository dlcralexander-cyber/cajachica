# Caja Chica – Corporación La Sirena (Python)

Programa para **registrar gastos**, ver el **dashboard con segmentadores** y generar la **rendición** en Excel.
Cada **mes es una caja** con su propio monto inicial y saldo. Viene cargado con:
- **Noviembre 2026** (cerrado): 67 gastos, fondo S/ 4,999.75, gastado S/ 4,979.05, saldo S/ 20.70.
- **Diciembre 2026** (abierto): monto **por confirmar**; si se suma el saldo de noviembre está como **Pendiente**.

El diseño sigue el estilo del Tablero de gestión de inventarios de La Sirena (cabecera azul con franja amarilla,
pestañas y tarjetas). Ya incluye `logo.png` (cabecera) e `icono.png` (ícono de la pestaña del navegador).

## Archivos
| Archivo | Para qué |
|---|---|
| `app.py` | La aplicación (pantallas) |
| `datos.py` | Lectura, guardado, cálculos y reporte de rendición |
| `caja_chica_datos.xlsx` | **Tu base de datos**: hojas Gastos, Periodos, Config, Catalogos, Reposiciones |
| `logo.png` / `icono.png` | Logo de la cabecera e ícono de la pestaña del navegador |
| `requirements.txt` | Librerías necesarias |
| `iniciar.bat` | Abre el programa con doble clic (Windows) |

## Instalar (una sola vez)
1. Instala Python 3.10 o superior desde https://www.python.org (marca "Add Python to PATH").
2. Abre una terminal en esta carpeta y ejecuta:
   ```
   pip install -r requirements.txt
   ```

## Usar
- Windows: doble clic en `iniciar.bat`.
- O en la terminal: `streamlit run app.py`
Se abre en el navegador (http://localhost:8501).

## Pantallas
Arriba: **Periodo de caja** (elige el mes o *Todos los meses*), **✏️ Monto del mes** (pones el monto inicial y
decides si se suma el saldo anterior: Sí / No / Pendiente) y **Segmentadores** (CECO, categoría, sustento, responsable).
- **Resumen del mes**: tarjetas (fondo, gastado, saldo con aviso de reposición, sin comprobante formal),
  gráficos por CECO, categoría, tipo de sustento, top 8 y cómo bajó el saldo en el mes.
- **Comparar meses**: tabla por mes (monto, saldo anterior, fondo, gastado, saldo, % usado) y gráficos mes a mes.
- **Registrar gasto**: eliges la caja del mes (por defecto el mes abierto); N° automático, IGV de facturas.
- **Gastos**: tabla editable del mes elegido (también puedes mover un gasto a otro mes en la columna Periodo).
- **Rendición**: grupos (con factura, planillas, sin comprobante), pendientes y **Excel de rendición del mes**.
- **Configuración**: tabla de meses (monto inicial, ¿suma saldo anterior?, abierto/cerrado), **Abrir mes nuevo**,
  reposiciones por mes y catálogo de CECOs.

## Cómo se calcula el saldo
Fondo del mes = monto inicial + reposiciones del mes + saldo del mes anterior (solo si «¿Suma saldo anterior?» = Sí).
Saldo = fondo del mes − gastos del mes. Con «Pendiente», el saldo anterior se muestra pero no se suma.
El mes de un gasto es el de la **caja** a la que pertenece, no la fecha del comprobante
(en noviembre hay 9 comprobantes con fecha de octubre y 3 de diciembre que se rindieron en esa caja).

## Notas
- Cada vez que guardas, el programa deja una copia `respaldo_caja_chica_datos.xlsx` con la versión anterior.
- Cierra `caja_chica_datos.xlsx` en Excel mientras usas el programa; si está abierto no se puede guardar.

---

# Publicar en la nube (GitHub + Streamlit Cloud + Google Sheets)

En la nube los datos se guardan en una **Google Sheet** (si no, se perderían al reiniciar la app).
El programa detecta solo dónde guardar: si encuentra la clave de Google en los Secrets usa Google Sheets;
si no, usa el Excel local.

## 1. Crear la llave de Google (una vez)
1. Entra a https://console.cloud.google.com y crea un proyecto (ej. "caja-chica").
2. En "APIs y servicios > Biblioteca" activa **Google Sheets API** y **Google Drive API**.
3. En "IAM y administración > Cuentas de servicio" crea una cuenta (ej. "caja-chica").
4. Entra a la cuenta creada > pestaña **Claves** > Agregar clave > **JSON**. Se descarga un archivo .json: guárdalo bien, es tu llave.

## 2. Crear la Google Sheet
1. Crea una hoja nueva en Google Sheets, por ejemplo "Caja Chica - datos".
2. Botón **Compartir** > pega el correo de la cuenta de servicio (está en el .json como `client_email`) > rol **Editor**.
3. Copia el enlace de la hoja.

## 3. Configurar los Secrets en tu PC
1. Copia `.streamlit/secrets.toml.ejemplo` como `.streamlit/secrets.toml`.
2. Pega el enlace de la hoja en `spreadsheet_url` y los datos del .json en `[gcp_service_account]`.

## 4. Subir los datos actuales a la Google Sheet (una vez)
```
pip install -r requirements.txt
python subir_a_google_sheets.py
```
Crea las pestañas Gastos, Periodos, Config, Catalogos y Reposiciones con los 67 gastos.

## 5. Subir el código a GitHub
1. Crea un repositorio **privado** en https://github.com/new
2. Sube: `app.py`, `datos.py`, `requirements.txt`, `.gitignore`, `.streamlit/config.toml` `logo.png` e `icono.png`.
   **No subas** `secrets.toml`, el `.json` ni `caja_chica_datos.xlsx` (tienen datos sensibles). El `.gitignore` ya los excluye.

## 6. Publicar en Streamlit Cloud
1. Entra a https://share.streamlit.io con tu cuenta de GitHub > **Create app**.
2. Elige tu repositorio, rama `main` y archivo `app.py`.
3. En **Advanced settings > Secrets** pega el contenido de tu `secrets.toml`.
4. **Deploy**. En 2-3 minutos tendrás tu enlace (ej. https://caja-chica-lasirena.streamlit.app).
5. En la app: **Settings > Sharing** > deja la app privada e invita por correo a quienes puedan verla.

Para actualizar el programa después, solo sube los cambios a GitHub: Streamlit Cloud se actualiza solo.
