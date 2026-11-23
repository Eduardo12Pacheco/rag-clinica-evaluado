/**
 * Spanish (Ecuador) UI strings. Every visible string lives here (DESIGN §1).
 * Keys are typed: components call `t("login.title")` and TypeScript rejects typos.
 */
export const esEC = {
  "app.name": "Ceibo Dental",
  "app.product": "Conocimiento RAG",
  "app.disclaimer": "Clínica ficticia con datos sintéticos — demostración de portafolio.",
  "common.cancel": "Cancelar",
  "common.confirm": "Confirmar",
  "common.save": "Guardar",
  "common.retry": "Reintentar",
  "common.close": "Cerrar",
  "common.loading": "Cargando…",
  "common.search": "Buscar",
  "common.actions": "Acciones",
  "common.millis": "{value} ms",
  "common.more": "Más acciones",
  "common.page": "Página {page} de {pages}",
  "common.previous": "Anterior",
  "common.next": "Siguiente",
  "common.copy": "Copiar",
  "common.copied": "Copiado",
  "nav.playground": "Playground",
  "nav.documentos": "Documentos",
  "nav.experimentos": "Experimentos",
  "nav.auditoria": "Auditoría",
  "nav.trazas": "Trazas",
  "nav.evaluacion": "Evaluación",
  "nav.ajustes": "Ajustes",
  "nav.expand": "Expandir navegación",
  "nav.collapse": "Contraer navegación",
  "nav.primary": "Navegación principal",
  "theme.toggle": "Cambiar tema",
  "theme.light": "Tema claro",
  "theme.dark": "Tema oscuro",
  "user.menu": "Menú de usuario",
  "user.logout": "Cerrar sesión",
  "user.role.recepcion": "Recepción",
  "user.role.clinician": "Clínico",
  "user.role.admin": "Administrador",
  "model.fake": "Fake · determinista",
  "model.offline": "Modelo no disponible",
  "model.online": "Ollama · {model}",
  "model.settings": "Ir a Ajustes",
  "demo.pill": "Demo",
  "search.placeholder": "Buscar o preguntar…",
  "search.hint": "Ctrl K",
  "login.title": "Ingresar a la consola",
  "login.subtitle": "Acceso para el equipo de la clínica",
  "login.username": "Usuario",
  "login.password": "Contraseña",
  "login.submit": "Ingresar",
  "login.submitting": "Ingresando…",
  "login.hint": "Usuarios de demo: ver `clinic-rag seed --demo-users`",
  "login.error": "Usuario o contraseña incorrectos.",
  "login.rateLimited": "Demasiados intentos fallidos. Intente más tarde.",
  "login.connection": "No se pudo conectar con el servidor.",
  "login.required": "Debe iniciar sesión para continuar.",
  "notFound.title": "Página no encontrada",
  "notFound.body": "La ruta que busca no existe en esta consola.",
  "notFound.action": "Volver al inicio",
  "error.title": "Algo salió mal",
  "error.body": "No se pudo cargar la información.",
  "error.offline": "El modelo local no está disponible. Revise la configuración.",
  "error.offline.action": "Abrir Ajustes",
  "empty.title": "Sin datos todavía",
  "empty.body": "No hay información para mostrar.",
  "table.empty": "No hay registros para mostrar.",
  "table.loading": "Cargando registros…",
  "badge.classification.p0": "P0 · Público",
  "badge.classification.p1": "P1 · Contacto",
  "badge.classification.p2": "P2 · Citas",
  "badge.classification.p3": "P3 · Clínico",
  "badge.classification.p4": "P4 · Interno",
  "badge.classification.public": "Público",
  "badge.classification.internal": "Interno",
  "badge.risk.low": "Riesgo bajo",
  "badge.risk.medium": "Riesgo medio",
  "badge.risk.high": "Riesgo alto",
  "badge.status.active": "Indexado",
  "badge.status.quarantined": "En cuarentena",
  "badge.status.deleted": "Eliminado",
  "badge.status.scheduled": "Programada",
  "badge.status.completed": "Completada",
  "badge.status.cancelled": "Cancelada",
  "badge.status.no_show": "No asistió",
  "badge.status.answered": "Respondida",
  "badge.status.abstained": "Sin información",
  "badge.status.out_of_domain": "Fuera de tema",
  "badge.status.blocked": "Bloqueada",
  "badge.conversation.bot": "Agente",
  "badge.conversation.human": "Humano",
  "badge.conversation.pending_approval": "Aprobación",
  "badge.conversation.locked": "Bloqueado",
  "badge.conversation.closed": "Cerrada",
  "drawer.close": "Cerrar panel",
  "dialog.close": "Cerrar diálogo",
  "toast.dismiss": "Descartar notificación",
  "tooltip.more": "Ver más",
} as const;

export type TranslationKey = keyof typeof esEC;

export type TranslationParams = Record<string, string | number>;

/**
 * Translate a key and interpolate `{param}` placeholders.
 * Unknown keys are impossible at compile time; runtime keys fall back to the key.
 */
export function translate(
  key: TranslationKey,
  params?: TranslationParams,
  catalog: Record<string, string> = esEC,
): string {
  const template = catalog[key] ?? key;
  if (!params) {
    return template;
  }
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match,
  );
}

export function t(key: TranslationKey, params?: TranslationParams): string {
  return translate(key, params);
}
