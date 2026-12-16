import {ID_RULE, RECORD_ID_PATTERN} from './id-diagnostics.mjs';
import { isDeepStrictEqual } from "node:util";
import { ZodError } from "./report-schema-bundle.mjs";

function leafMessage(issue) {
  return issue.code === "invalid_format" && issue.format === "regex" && !issue.message.includes(ID_RULE) && !issue.message.includes(issue.pattern)
    ? issue.message + " (pattern: " + issue.pattern + ")"
    : issue.message;
}

// ID messages contain values; group equal constraints while bounding those values.
function idIssueValue(issue) {
  const suffix = '; ' + ID_RULE;
  return issue.code === 'invalid_format' && issue.pattern === String(RECORD_ID_PATTERN) &&
    issue.message.startsWith('invalid ID ') && issue.message.endsWith(suffix)
    ? issue.message.slice('invalid ID '.length, -suffix.length) : undefined;
}
function compactLeaves(issues) {
  const fields = new Map();
  for (const {path, ...issue} of issues) {
    const key = JSON.stringify(path);
    if (!fields.has(key)) fields.set(key, {path, issues: []});
    fields.get(key).issues.push(issue);
  }
  const groups = new Map();
  for (const {path, issues} of fields.values()) {
    // Compare complete constraints, not just message text.
    let key;
    try { key = JSON.stringify(issues.map(issue => idIssueValue(issue) === undefined ? issue : {...issue, message:'invalid ID'})); } catch { return; }
    if (!groups.has(key)) groups.set(key, {paths: [], issues, idValues:issues.map(() => new Set())});
    issues.forEach((issue,index) => { const value=idIssueValue(issue); if(value !== undefined) groups.get(key).idValues[index].add(value); });
    const location = validationPath(path);
    groups.get(key).paths.push(location);
  }
  return [...groups.values()].map(({paths, issues, idValues}) =>
    paths.join(", ") + ": " + [...new Set(issues.map((issue,index) => {
      const values=[...idValues[index]];
      if(values.length <= 1) return leafMessage(issue);
      return 'invalid IDs: ' + values.slice(0,5).join(', ') +
        (values.length > 5 ? ' ... and ' + (values.length-5) + ' more' : '') + '; ' + ID_RULE;
    }))].join("; ")
  ).join("\n");
}


function validationPath(path) {
  return path.map((part, index) =>
    typeof part === "string" && /^[A-Za-z_$][\w$]*$/.test(part)
      ? (index ? "." : "") + part : "[" + JSON.stringify(part) + "]"
  ).join("") || "(root)";
}

function formatIssues(issues, prefix = []) {
  const parts = [], leaves = [], unions = new Map();
  for (const issue of issues) {
    const path = [...prefix, ...issue.path];
    const simplePath = path.every(part => typeof part === "string" || typeof part === "number");
    const unknownKeys = issue.code === "unrecognized_keys" &&
      Array.isArray(issue.keys) && issue.keys.every(key => typeof key === "string") &&
      Object.keys(issue).every(key => ["code", "path", "message", "keys"].includes(key));
    const stringFormat = issue.code === "invalid_format" && ["regex", "uuid", "datetime"].includes(issue.format) &&
      issue.origin === "string" && typeof issue.pattern === "string" && typeof issue.message === "string" &&
      Object.keys(issue).every(key => ["code", "format", "origin", "pattern", "path", "message"].includes(key));
    if (simplePath && ((["too_small", "too_big", "invalid_type", "invalid_value", "custom"].includes(issue.code) && !issue.params) || unknownKeys || stringFormat)) {
      if (!leaves.length) parts.push({type: "leaves", issues: leaves});
      leaves.push({...issue, path});
      continue;
    }
    // Preserve alternative boundaries and unfamiliar diagnostics. Only the
    // outer location may differ when grouping complete union failures.
    const union = issue.code === "invalid_union" && simplePath &&
      issue.inclusive !== false && Array.isArray(issue.errors) && issue.errors.length > 0 &&
      issue.errors.every(branch => Array.isArray(branch) && branch.length > 0) &&
      Object.keys(issue).every(key => ["code", "path", "message", "errors", "inclusive"].includes(key));
    if (union) {
      const {path: location, ...constraints} = issue;
      let key;
      try { key = JSON.stringify(constraints); } catch { /* Keep non-JSON diagnostics separate. */ }
      const group = key === undefined ? undefined : unions.get(key);
      if (group && isDeepStrictEqual(group.constraints, constraints)) group.paths.push(path);
      else {
        const part = {type: "union", constraints, paths: [path]};
        parts.push(part);
        if (key !== undefined) unions.set(key, part);
      }
    } else parts.push({type: "raw", text: new ZodError([{...issue, path}]).message});
  }
  return parts.map(part => {
    if (part.type === "leaves") return compactLeaves(part.issues) ?? new ZodError(part.issues).message;
    if (part.type === "raw") return part.text;
    const grouped = part.paths.length > 1;
    const branches = part.constraints.errors.map((branch, index) =>
      "  Alternative " + (index + 1) + ":\n" +
      formatIssues(branch, grouped ? [] : part.paths[0]).split("\n").map(line => "    " + line).join("\n")
    );
    return part.paths.map(validationPath).join(", ") + ": " + part.constraints.message + "\n" +
      (grouped ? "  Paths below are relative to each listed location.\n" : "") + branches.join("\n");
  }).join("\n");
}

// Keep the original validator and JSON Schema; only format its failing issues.
// Standard Schema is the SDK's supported validation interface.
export function withCompactValidation(schema) {
  const standard = schema["~standard"];
  return {"~standard": {
    ...standard,
    async validate(value) {
      const result = await standard.validate(value);
      return result.issues?.length
        ? {issues: [{message: formatIssues(result.issues)}]}
        : result;
    },
  }};
}

function validationMessage(error) {
  if (error instanceof ZodError && error.issues.length) return formatIssues(error.issues);
}

// Small model-facing diagnostics. Preserve the cause; never guess scientific repairs.
export function errorDetails(error) {
  const code = error.code ?? error.cause?.code ?? "operation_failed";
  const recovery = error.recovery ?? {
    ENOENT: "Check that the indicated path and required companion files exist on the MCP server's machine.",
    EACCES: "Check access to the indicated path. For output/state files, select a writable directory; request host permission if sandbox access is blocked.",
    EPERM: "Check access to the indicated path. For output/state files, select a writable directory; request host permission if sandbox access is blocked.",
    EROFS: "The destination is read-only. Select a writable output/state directory, separate from the original data.",
    EADDRINUSE: "The localhost port is occupied. Stop the conflicting server or choose another port.",
    ECONNREFUSED: "Check that the service at the refused address is running before retrying.",
    viewer_closing: "Wait for the viewer to finish closing. To display the saved report, use open_report with its report_id.",
    viewer_startup_timeout: "Inspect the indicated server log for the startup cause before retrying.",
    viewer_exited: "Inspect the indicated server log for the startup cause before retrying.",
  }[code];
  const deniedListen = ["EACCES", "EPERM"].includes(code) && error.syscall === "listen";
  return {
    error: validationMessage(error) ?? error.message ?? String(error),
    code,
    ...(error.expected_revision !== undefined ? {expected_revision:error.expected_revision} : {}),
    ...(error.current_revision !== undefined ? {current_revision:error.current_revision} : {}),
    ...(error.diagnostic ? {diagnostic:error.diagnostic} : {}),
    ...(error.molecule_id !== undefined ? { molecule_id: error.molecule_id } : {}),
    ...(error.atom_id !== undefined ? { atom_id: error.atom_id } : {}),
    ...(error.path ? { path: error.path } : {}),
    ...(error.log_path ? { log_path: error.log_path } : {}),
    ...(error.setup_command ? { setup_command: error.setup_command } : {}),
    ...(deniedListen
      ? { recovery: "The host denied binding a localhost port. Request local-server permission through the host before retrying." }
      : recovery ? { recovery } : {}),
  };
}
