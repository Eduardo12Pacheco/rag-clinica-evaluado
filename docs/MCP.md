# Servidor MCP

`clinic-rag` expone el asistente de conocimiento de la Clínica Dental Ceibo como
servidor **MCP** (Model Context Protocol) mediante el SDK oficial `mcp` 2.x. MCP
permite que un cliente compatibles (Claude Desktop, Claude Code, Cursor, VS Code,
el Inspector) descubra y llame herramientas estructuradas sin escribir código de
integración.

> Clínica ficticia con datos sintéticos — demostración de portafolio.

## Herramientas

El servidor es de **solo lectura**: no crea, modifica ni elimina documentos.

| Herramienta | Propósito | Salida |
|---|---|---|
| `search_clinic_knowledge` | Recuperación híbrida (BM25 + vectorial + RRF) con el rol del servidor | `items[]` con `chunk_id`, `doc_id`, `title`, `heading_path`, `text`, `score` y `classification` |
| `answer_clinic_question` | Pipeline RAG completo con guardas, citas y abstención | `status`, `answer`, `abstained`, `partial`, `citations[]` y `trace_id` |
| `list_documents` | Documentos visibles para el rol | `items[]` con id, título, clasificación, estado, versión y número de fragmentos |

Todas las herramientas declaran `read_only_hint: true` y `open_world_hint: false`,
y publican un `outputSchema` estructurado. `k` se limita al rango 1–20; las
preguntas y consultas vacías o de más de 1.000 caracteres devuelven un error de
herramienta (`isError: true`).

## Roles y control de acceso

El rol se fija al **construir el servidor**, nunca por un argumento de la
herramienta:

- `--role patient` (por defecto): solo fragmentos `public` (P0). No puede ver el
  protocolo interno de recepción ni sus teléfonos.
- `--role operator`: además de los públicos, ve el documento interno (P4) para
  tareas de recepción.

Dentro de `clinic-rag serve` se montan dos servidores independientes:

- `/mcp/patient/`: acepta claves `patient` u `operator`, pero siempre responde con
  el rol `patient`.
- `/mcp/operator/`: exige una clave `operator`.

Las claves de API se envían como `Authorization: Bearer ckr_…`; sin clave la
respuesta es `401` y con un rol insuficiente es `403`. La implementación real del
verificador de claves llega con la API REST (T15); el montaje recibe la interfaz
`ApiKeyVerifier`.

## Transportes

### stdio (por defecto)

```bash
clinic-rag mcp serve
clinic-rag mcp serve --role operator
```

El canal stdio está reservado al protocolo JSON-RPC: **stdout solo contiene
mensajes JSON-RPC** y todos los logs van a stderr. No use `print()` en procesos
que envuelvan el servidor. El rol `operator` por stdio exige el flag explícito y
emite una advertencia en stderr.

### Streamable HTTP

```bash
clinic-rag mcp serve --transport http --port 24001
clinic-rag mcp serve --transport http --port 24001 --role operator
```

El endpoint es `http://127.0.0.1:24001/mcp`. Por defecto escucha en loopback; el
SDK activa la protección contra DNS rebinding para `localhost` (`Host`/`Origin`
inesperados reciben `421`). Si publica el puerto detrás de un proxy, configure
los hosts y orígenes permitidos de forma explícita.

### Autodiagnóstico

```bash
clinic-rag --fake --home "$CLINIC_HOME" mcp serve --selftest
```

Construye el servidor en proceso, lista las herramientas con el cliente oficial
y responde `ok`; útil para empaquetados y contenedores.

## Configuración de clientes

`clinic-rag mcp config --client <nombre>` imprime un fragmento listo para pegar.
Los clientes JSON emiten JSON válido; Claude Code emite el comando de CLI.

Los ejemplos siguientes usan `clinica-ceibo` como nombre del servidor y
`<ruta-absoluta-a-clinic-rag>` para el ejecutable instalado (`which clinic-rag`).
Si prefiere el módulo, use `python -m clinic_rag mcp serve`.

### Claude Desktop (stdio)

Archivo `claude_desktop_config.json` (macOS: `~/Library/Application Support/Claude/`,
Windows: `%APPDATA%\Claude\`):

```json
{
  "mcpServers": {
    "clinica-ceibo": {
      "command": "<ruta-absoluta-a-clinic-rag>",
      "args": ["mcp", "serve", "--role", "patient"],
      "env": { "CLINIC_HOME": "<ruta-absoluta-del-directorio-de-datos>" }
    }
  }
}
```

Claude Desktop no admite servidores HTTP en este archivo: se añaden desde su
interfaz de **Connectors**, por lo que `mcp config --client claude-desktop
--transport http` devuelve un error explicativo.

### Claude Code (stdio)

```bash
claude mcp add --transport stdio clinica-ceibo -- clinic-rag mcp serve --role patient
```

El `--` separa las opciones de Claude Code del comando del servidor.

### Claude Code (HTTP)

```bash
claude mcp add --transport http clinica-ceibo http://127.0.0.1:24001/mcp \
  --header "Authorization: Bearer <CLINIC_API_KEY>"
```

### Proyecto `.mcp.json` (Claude Code, HTTP)

```json
{
  "mcpServers": {
    "clinica-ceibo": {
      "type": "http",
      "url": "http://127.0.0.1:24001/mcp"
    }
  }
}
```

Una entrada con `url` pero sin `type` es un error de configuración en Claude Code.

### Cursor

`.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "clinica-ceibo": {
      "command": "clinic-rag",
      "args": ["mcp", "serve"]
    }
  }
}
```

Para HTTP, `mcp config --client cursor --transport http` genera la variante con
`url` y cabecera `Authorization`.

### VS Code

`.vscode/mcp.json`:

```json
{
  "servers": {
    "clinica-ceibo": {
      "type": "stdio",
      "command": "clinic-rag",
      "args": ["mcp", "serve"]
    }
  }
}
```

### Cliente genérico / Inspector

```bash
npx @modelcontextprotocol/inspector clinic-rag mcp serve --role patient
```

Alternativas de lanzamiento sin instalación global:

```bash
uvx --from <wheel-url> clinic-rag mcp serve --role patient
python -m clinic_rag mcp serve --role patient
```

## Seguridad

- **Rol ligado al servidor/credencial**: ninguna herramienta acepta `role`; no hay
  forma de elevar el acceso desde una llamada.
- **Solo lectura**: no existen herramientas de escritura, borrado ni ejecución.
- **Filtro de recuperación**: el `clearance` se aplica en las consultas SQL y se
  revalida después de la fusión; los documentos internos nunca entran en el
  contexto de un servidor `patient`.
- **Sin secretos en la salida**: los logs y trazas redactan cédulas, teléfonos,
  correos y claves.
- **Loopback por defecto**: HTTP escucha en `127.0.0.1` y aplica la protección
  DNS-rebinding del SDK.

## Solución de problemas

- **stdout contaminado**: si el cliente no completa el handshake, revise que el
  proceso no escriba nada en stdout. `clinic-rag` envía logs a stderr; ejecute con
  `--verbose` solo si necesita más detalle.
- **Ruta del ejecutable**: los snippets JSON usan rutas absolutas. Si el cliente
  no encuentra `clinic-rag`, ejecute `which clinic-rag` o use
  `python -m clinic_rag mcp serve`.
- **`Mcp-Session-Id`**: el transporte HTTP mantiene una sesión por cliente. Si
  reinicia el servidor, reinicie también la conexión del cliente; las sesiones no
  se reanudan tras un reinicio.
- **401/403**: verifique que la clave se envía como `Bearer ckr_…` y que el rol
  de la clave coincide con el montaje (`/mcp/operator/` exige `operator`).
- **`Task group is not initialized`**: un host que monta los servidores MCP debe
  entrar `McpMount.lifespan` en su propio lifespan; las apps montadas no ejecutan
  su lifespan. `clinic-rag serve` ya lo hace.
- **Datos vacíos**: ejecute `clinic-rag --fake seed` sobre el `CLINIC_HOME` que
  usará el servidor.
