import { build } from "esbuild";

await build({
  entryPoints: ["blog.js"],
  bundle: true,
  minify: true,
  format: "iife",
  outfile: "../portfolio/static/portfolio/blog.js",
  define: {
    "process.env.NODE_ENV": '"production"',
    "__VUE_OPTIONS_API__": "true",
    "__VUE_PROD_DEVTOOLS__": "false",
    "__VUE_PROD_HYDRATION_MISMATCH_DETAILS__": "false"
  }
});
