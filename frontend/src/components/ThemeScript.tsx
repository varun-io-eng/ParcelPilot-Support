import { THEME_STORAGE_KEY } from "@/lib/theme";

export default function ThemeScript() {
  const script = `
    (function () {
      try {
        var theme = localStorage.getItem("${THEME_STORAGE_KEY}");
        document.documentElement.setAttribute(
          "data-theme",
          theme === "dark" ? "dark" : "light"
        );
      } catch (e) {
        document.documentElement.setAttribute("data-theme", "light");
      }
    })();
  `;

  return <script dangerouslySetInnerHTML={{ __html: script }} />;
}
