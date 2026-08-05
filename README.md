# ⚡ Agendador Dual UdeG: LEO 🦁 & SIIAU Clásico 🏢

Este proyecto es una herramienta avanzada para automatizar la gestión escolar de estudiantes de la **Universidad de Guadalajara (UdeG)**. Cuenta con un motor de ejecución dual que soporta tanto la plataforma moderna **LEO (`leoalumnos.udg.mx`)** como el portal tradicional **SIIAU Clásico (`mw.siiau.udg.mx`)**.

Adicionalmente, incluye un **Bot de Cupos** optimizado para SIIAU clásico que intenta inscribir materias repetidamente hasta que haya un lugar libre.

---

## ✨ Características Principales

1. **Motor Dual Integrado**:
   * **LEO (API REST)**: Consultas instantáneas de horario, perfil del estudiante y kardex general.
   * **SIIAU Clásico (Web Scraping)**: Inscripción (alta) y desinscripción (baja) de materias omitiendo las restricciones temporales de LEO.
2. **Bot de Cupos Automatizado**:
   * Monitorea e intenta agendar en bucle uno o varios NRCs.
   * Cuenta con reconexión automática si expira la sesión clásica.
   * Verifica contra tu horario escolar en tiempo real para confirmar el éxito real de la inscripción.
3. **Caché y SSO Inteligente**:
   * Resuelve el Single Sign-On (SSO) de escolar de forma invisible e inicializa cookies a nivel de red sin abrir navegadores visibles la mayor parte del tiempo.
   * Mantiene un caché local cifrado de sesión de LEO para evitar logins interactivos reiterados.
   * Permite importar sesiones manualmente en entornos de servidor/SSH sin interfaz gráfica.

---

## 🛠️ Guía de Instalación para Otra Computadora

Sigue estos pasos detallados para configurar y correr este proyecto en cualquier máquina (Linux, macOS o Windows).

### 1. Requisitos Previos
Asegúrate de tener instalados los siguientes componentes en el sistema:
* **Python 3.10** o superior.
* **Node.js** (necesario para generar las firmas matemáticas de seguridad requeridas por la API de LEO).
* **Git** (opcional, para clonar el repositorio).

---

### 2. Instalación de Dependencias

1. **Clona o copia el proyecto** en la nueva computadora e ingresa al directorio:
   ```bash
   git clone <url-del-repositorio>
   cd web-scraping-siiau
   ```

2. **Instala dependencias del sistema y de Python** usando **Poetry** (recomendado):
   ```bash
   # Instala poetry si no lo tienes
   pip install poetry
   
   # Instala las dependencias del proyecto
   poetry install
   ```

   *(Opcional - Si no deseas usar Poetry, puedes instalar directamente con pip):*
   ```bash
   pip install -r requirements.txt
   ```

3. **Instala las dependencias de Node.js** (necesarias para generar cabeceras de LEO):
   ```bash
   npm install
   ```

4. **Instala los binarios del navegador de Playwright**:
   Para que LEO pueda automatizar el inicio de sesión y la resolución de Turnstile (Cloudflare) cuando no haya caché disponible:
   ```bash
   poetry run playwright install chromium
   ```

---

### 3. Configuración de Credenciales

Crea un archivo llamado **`.env`** en la raíz del proyecto y agrega tus datos de acceso:

```env
# Credenciales oficiales de SIIAU / LEO
LEO_CODIGO=tu_codigo_de_alumno
LEO_NIP=tu_nip_o_contrasena

# (Opcional) Canal de notificaciones push de ntfy
NTFY_TOPIC=un_nombre_de_topico_unico_y_secreto
```

> [!TIP]
> **¿Qué es ntfy?**
> [ntfy.sh](https://ntfy.sh) es una plataforma gratuita que te permite recibir notificaciones push en tu celular o PC de forma inmediata sin registrarte ni usar tokens.
> 1. Instala la app de **ntfy** en tu celular (iOS/Android).
> 2. Suscríbete al tópico que definas en tu `.env` (ej: `agenda_siiau_mi_secreto_123`).
> 3. El bot te avisará instantáneamente cuando empiece a correr, cuando se agende con éxito una materia, o si ocurre un fallo crítico.

---

## 🚀 Guía de Ejecución

Una vez que completes la instalación, tienes tres formas de ejecutar la herramienta:

### A. Consola Dual Interactiva (Recomendado)
Para gestionar tu horario en LEO o en SIIAU tradicional de forma interactiva en la terminal, ejecuta:
```bash
poetry run python agendador_dual.py
```

### B. Lanzar el Bot de Cupos (Auto-Agendar)
Para dejar el bot ejecutándose en bucle e intentar inscribir una lista de NRCs de forma persistente hasta que se libere un lugar:
```bash
# Sintaxis: poetry run python agendador_siiau_bot.py <NRCs_separados_por_comas>
poetry run python agendador_siiau_bot.py 213477,216499
```
*El bot iniciará sesión, checará tu horario actual, y si no tienes esas materias registradas, las intentará inscribir cada 12 segundos (o el intervalo que configures).*

### C. Importar Sesión Manualmente (Para Servidores / VPS / SSH)
Si corres el proyecto en una terminal remota sin display gráfico, Playwright no podrá abrir la ventana del navegador interactivo para que resuelvas el Turnstile de Cloudflare en LEO. 

Para resolverlo:
1. Inicia sesión en LEO en el navegador de tu computadora normal.
2. Abre DevTools (F12) → Pestaña **Console** → Pega esto y presiona Enter:
   ```javascript
   copy(localStorage.getItem('userSessionData'))
   ```
3. En la computadora remota (servidor), corre el script de guardado manual:
   ```bash
   poetry run python save_session.py
   ```
4. Pega el JSON que se copió a tu portapapeles. El script guardará el token en el caché local [`.leo_session_cache.json`](file:///home/moises/Programas/Agendador%20SIIAU/web-scraping-siiau/.leo_session_cache.json) y el agendador LEO funcionará de inmediato sin necesidad de levantar navegadores en el servidor.

---

## 📁 Estructura del Proyecto

* **`agendador_dual.py`**: Interfaz de consola unificada para ambos motores.
* **`agendador_siiau_bot.py`**: Bot para forzar el registro de materias mediante reintentos.
* **`save_session.py`**: Importador manual de sesiones para entornos CLI.
* **`leo_headers.js`**: Generador de firmas criptográficas para la API de LEO (Node.js).
* **`src/siiau/`**: Módulo del cliente tradicional (scraping PrimeFaces, SSO y escolar).
* **`src/leo/`**: Módulo del cliente moderno LEO (Playwright y API REST).
