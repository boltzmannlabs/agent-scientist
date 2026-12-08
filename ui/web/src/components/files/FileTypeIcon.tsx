import {
  BookOpen,
  Dna,
  File as FileIcon,
  FileArchive,
  FileCode2,
  FileImage,
  FileJson2,
  FileSpreadsheet,
  FileText,
  FlaskConical,
} from "lucide-react";

const SPREADSHEET_EXTS = new Set(["csv", "tsv", "xlsx", "xls"]);
const PROTEIN_EXTS = new Set(["pdb", "cif", "mmcif", "ent"]);
const MOLECULE_EXTS = new Set(["sdf", "mol", "mol2", "xyz"]);
const IMAGE_EXTS = new Set(["png", "jpg", "jpeg", "gif", "webp", "bmp", "svg", "tif", "tiff"]);
const DATA_EXTS = new Set(["json", "yaml", "yml", "toml", "xml"]);
const CODE_EXTS = new Set(["py", "js", "jsx", "ts", "tsx", "sh", "bash", "css", "html", "sql", "r"]);
const PDF_EXTS = new Set(["pdf"]);
const DOC_EXTS = new Set(["md", "txt", "log", "doc", "docx", "rtf"]);
const ARCHIVE_EXTS = new Set(["zip", "tar", "gz", "tgz", "bz2", "xz"]);

export function fileExtension(name: string): string {
  const base = name.split(/[\\/]/).pop() || name;
  const dot = base.lastIndexOf(".");
  return dot > 0 ? base.slice(dot + 1).toLowerCase() : "";
}

export function isImageFilename(name: string): boolean {
  return IMAGE_EXTS.has(fileExtension(name));
}

export function fileKind(name: string): "spreadsheet" | "protein" | "molecule" | "image" | "data" | "code" | "pdf" | "doc" | "archive" | "file" {
  const ext = fileExtension(name);
  if (SPREADSHEET_EXTS.has(ext)) return "spreadsheet";
  if (PROTEIN_EXTS.has(ext)) return "protein";
  if (MOLECULE_EXTS.has(ext)) return "molecule";
  if (IMAGE_EXTS.has(ext)) return "image";
  if (DATA_EXTS.has(ext)) return "data";
  if (CODE_EXTS.has(ext)) return "code";
  if (PDF_EXTS.has(ext)) return "pdf";
  if (DOC_EXTS.has(ext)) return "doc";
  if (ARCHIVE_EXTS.has(ext)) return "archive";
  return "file";
}

export function FileTypeIcon({
  name,
  size = 14,
  className = "",
}: {
  name: string;
  size?: number;
  className?: string;
}) {
  const kind = fileKind(name);
  const props = { size, "aria-hidden": true as const, "data-file-kind": kind };
  switch (kind) {
    case "spreadsheet":
      return <FileSpreadsheet {...props} className={`shrink-0 text-emerald-500 ${className}`.trim()} />;
    case "protein":
      return <Dna {...props} className={`shrink-0 text-[var(--boltz-purple-soft)] ${className}`.trim()} />;
    case "molecule":
      return <FlaskConical {...props} className={`shrink-0 text-fuchsia-400 ${className}`.trim()} />;
    case "image":
      return <FileImage {...props} className={`shrink-0 text-sky-500 ${className}`.trim()} />;
    case "data":
      return <FileJson2 {...props} className={`shrink-0 text-amber-500 ${className}`.trim()} />;
    case "code":
      return <FileCode2 {...props} className={`shrink-0 text-indigo-400 ${className}`.trim()} />;
    case "pdf":
      return <BookOpen {...props} className={`shrink-0 text-rose-400 ${className}`.trim()} />;
    case "doc":
      return <FileText {...props} className={`shrink-0 text-cyan-400 ${className}`.trim()} />;
    case "archive":
      return <FileArchive {...props} className={`shrink-0 text-orange-400 ${className}`.trim()} />;
    default:
      return <FileIcon {...props} className={`shrink-0 text-[var(--boltz-text-secondary)] ${className}`.trim()} />;
  }
}
