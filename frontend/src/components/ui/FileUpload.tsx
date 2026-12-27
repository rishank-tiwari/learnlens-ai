import { useId, useRef, useState, type DragEvent } from "react";
import { AlertCircle, Upload } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/cn";

export interface FileUploadProps {
  accept: string;
  multiple?: boolean;
  maxFileSizeMb?: number;
  title: string;
  description: string;
  formatHint: string;
  buttonLabel?: string;
  onFilesSelected: (files: File[]) => void;
  className?: string;
}

export function FileUpload({
  accept,
  multiple = false,
  maxFileSizeMb = 15,
  title,
  description,
  formatHint,
  buttonLabel = "Choose files",
  onFilesSelected,
  className,
}: FileUploadProps) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const acceptedTokens = accept
    .split(",")
    .map((t) => t.trim().toLowerCase())
    .filter(Boolean);

  const isFileAllowed = (file: File): boolean => {
    if (acceptedTokens.length === 0) return true;
    const lowerName = file.name.toLowerCase();
    const lowerType = file.type.toLowerCase();

    return acceptedTokens.some((token) => {
      if (token.startsWith(".")) return lowerName.endsWith(token);
      if (token.endsWith("/*")) return lowerType.startsWith(token.slice(0, -1));
      return lowerType === token;
    });
  };

  const handleIncoming = (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;

    const files = Array.from(fileList);
    const maxBytes = maxFileSizeMb * 1024 * 1024;
    const valid: File[] = [];
    const rejected: string[] = [];

    for (const file of files) {
      if (!isFileAllowed(file)) {
        rejected.push(`"${file.name}" is not a supported file type.`);
      } else if (file.size > maxBytes) {
        rejected.push(`"${file.name}" is larger than ${maxFileSizeMb} MB.`);
      } else {
        valid.push(file);
      }
    }

    setErrorMessage(rejected.length > 0 ? rejected[0] : null);

    if (valid.length > 0) {
      onFilesSelected(multiple ? valid : [valid[0]]);
    }

    if (inputRef.current) {
      inputRef.current.value = "";
    }
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(true);
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    handleIncoming(event.dataTransfer.files);
  };

  return (
    <div className={cn("space-y-2.5", className)}>
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={cn(
          "flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors",
          dragging
            ? "border-sky bg-brand-soft"
            : "border-sage-border bg-grid-sage hover:border-sky/70"
        )}
      >
        <div
          className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-sage-border bg-white text-brand shadow-card"
          aria-hidden="true"
        >
          <Upload className="h-5 w-5" />
        </div>

        <p className="text-sm font-semibold text-ink">{title}</p>
        <p className="mt-1 max-w-md text-xs leading-relaxed text-ink-secondary">
          {description}
        </p>

        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept={accept}
          multiple={multiple}
          onChange={(event) => handleIncoming(event.target.files)}
          className="sr-only"
        />

        <div className="mt-4">
          <Button
            variant="primary"
            size="sm"
            onClick={() => inputRef.current?.click()}
          >
            {buttonLabel}
          </Button>
        </div>

        <p className="mt-3 rounded-full bg-white/85 px-3 py-1 text-[11px] font-medium text-ink-muted border border-line">
          {formatHint}
        </p>
      </div>

      {errorMessage && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-danger-border bg-danger-soft/80 px-3.5 py-2.5 text-xs text-danger"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{errorMessage}</span>
        </div>
      )}
    </div>
  );
}