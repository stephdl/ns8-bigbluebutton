// The browser may report a regional language, like pt-BR: try a regional file, with an
// underscore in its name, then the bare language.
export async function loadLanguage(lang) {
  const candidates = [lang.replace("-", "_")];
  if (lang.includes("-")) {
    candidates.push(lang.split("-")[0]);
  }
  if (!candidates.includes("en")) {
    candidates.push("en");
  }

  for (const candidate of candidates) {
    try {
      return await import(
        /* webpackChunkName: "lang-[request]" */ `../../public/i18n/${candidate}/translation.json`
      );
    } catch (error) {
      console.warn(`Cannot import ${candidate} language messages.`, error);
    }
  }
}
