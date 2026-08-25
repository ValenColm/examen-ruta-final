import es from "./es.json";
import en from "./en.json";
type Lang = "es" | "en";
const dict: Record<Lang, Record<string, string>> = { es, en };
let current: Lang = (localStorage.getItem("lang") as Lang) || "es";
export const t = (key: string) => dict[current][key] ?? key;
export const setLang = (l: Lang) => { current = l; localStorage.setItem("lang", l); location.reload(); };
export const getLang = () => current;
