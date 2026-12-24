import path from "node:path";

const MODULE_FILE = /^(.*[\\/]modules[\\/][^\\/]+[\\/]web)[\\/]/;
const PRIVATE_PACKAGE = /^(@jimi\/web|@jimi-modules\/[^/]+)(\/|$)/;

/** A module's web code may use packages, but never the shell or another module. */
export const moduleBoundary = {
  meta: {
    type: "problem",
    schema: [],
    messages: {
      forbidden:
        "A module may import only its own files and published packages such as @jimi/web-sdk.",
    },
  },
  create(context) {
    const root = MODULE_FILE.exec(context.filename)?.[1];
    if (!root) return {};

    function check(node) {
      const target = node.source?.value;
      if (typeof target !== "string") return;
      const isPath = target.startsWith(".") || path.isAbsolute(target);
      const inside = path
        .resolve(path.dirname(context.filename), target)
        .startsWith(root + path.sep);
      if (isPath ? !inside : PRIVATE_PACKAGE.test(target)) {
        context.report({ node, messageId: "forbidden" });
      }
    }

    return {
      ImportDeclaration: check,
      ImportExpression: check,
      ExportNamedDeclaration: check,
      ExportAllDeclaration: check,
    };
  },
};
