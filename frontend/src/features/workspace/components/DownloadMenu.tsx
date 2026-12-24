import { ChevronDown, Download, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import type { FileInfo } from "@/lib/api/types";
import { fileLabel, resumeFile } from "../files";

/** Download the resume in one click, or pick another file. Edits are put into the files first. */
export function DownloadMenu({
  outputs,
  disabled,
  loading,
  onDownload,
}: {
  outputs: FileInfo[];
  disabled?: boolean;
  loading?: boolean;
  onDownload: (pick?: (files: FileInfo[]) => FileInfo | undefined) => void;
}) {
  const order = ["Resume.pdf", "Resume.docx", "Cover letter.pdf", "Cover letter.docx"];
  const rank = (f: FileInfo) => (order.indexOf(fileLabel(f.name).id) + order.length + 1) % (order.length + 1); // anything else goes last
  const files = [...outputs].sort((a, b) => rank(a) - rank(b));
  const main = resumeFile(outputs);
  return (
    <div className="flex">
      <Button variant="gradient" className="rounded-r-none" onClick={() => onDownload()} disabled={disabled} loading={loading}>
        {!loading && <Download />} {main?.name.endsWith(".docx") ? "Download Word" : "Download PDF"}
      </Button>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="gradient" className="rounded-l-none border-l border-white/20 px-2.5" disabled={disabled || loading || !files.length} aria-label="Other files">
            <ChevronDown />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-56">
          {files.map((f) => {
            const { kind, ext } = fileLabel(f.name);
            return (
              <DropdownMenuItem key={f.name} onSelect={() => onDownload((all) => all.find((x) => fileLabel(x.name).id === fileLabel(f.name).id))}>
                <FileText />
                <span className="flex-1">{kind}</span>
                <span className="text-[11px] text-muted-foreground">{ext}</span>
              </DropdownMenuItem>
            );
          })}
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
}
