/** What each generated file is, and which one a plain "Download" means. */
import type { FileInfo } from "@/lib/api/types";

export function fileLabel(name: string) {
  const ext = name.slice(name.lastIndexOf("."));
  const kind = name.startsWith("out_cover_letter_") ? "Cover letter" : name.endsWith("_report.md") ? "Tailoring report" : "Resume";
  const type = ext === ".pdf" ? "PDF" : ext === ".docx" ? "Word" : "Text";
  return { id: `${kind}${ext}`, kind, ext: type };
}

/** The resume to send: the PDF, or the Word file where no PDF can be made. */
export function resumeFile(files: FileInfo[]): FileInfo | undefined {
  return files.find((f) => fileLabel(f.name).id === "Resume.pdf") ?? files.find((f) => fileLabel(f.name).id === "Resume.docx");
}
