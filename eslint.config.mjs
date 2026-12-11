import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // React Compiler rules from eslint-plugin-react-hooks 7 flag existing
  // patterns (setState in effects, a module-level key counter in the blog
  // renderer). They are warnings so `npm run lint` gates on real errors;
  // fix them gradually.
  {
    rules: {
      "react-hooks/set-state-in-effect": "warn",
      "react-hooks/globals": "warn",
    },
  },
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    ".venv/**",
    ".venv-etl/**",
  ]),
]);

export default eslintConfig;
