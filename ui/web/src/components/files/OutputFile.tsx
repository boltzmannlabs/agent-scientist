import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router';
import { ChevronLeft, ChevronRight, Download, Eye, FolderOpen } from 'lucide-react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@sci/ui/ui/components/dialog';
import { Button } from '@sci/ui/ui/components/button';
import { api } from '@/lib/api';
import { errorMessage } from '@/lib/api-error';
import { downloadOutputFile, outputFilesLink, type OutputFileReference, type OutputFileScope } from '@/lib/output-files';
import { BoltzmannHexLogo } from '@/components/boltzmann-ui/BoltzmannHexLogo';
import { FileTypeIcon } from './FileTypeIcon';
import { useTheme, type DashboardTheme } from '@/themes';

const CsvDataViewer = lazy(() => import('@/components/Custom_boltz_components/csv_viewer/csv_viewer'));
const D3tree = lazy(() => import('@/components/Custom_boltz_components/synthectic_routes/D3tree'));
const PorteineViewer = lazy(() => import('@/components/Custom_boltz_components/protein_viewers/MolstarComp'));
const MAX_PREVIEW_BYTES = 20 * 1024 * 1024;
const VIEWER_WIDTH = 'w-[75vw]';

function getDialogThemeStyles(theme: DashboardTheme) {
  const { palette, colorOverrides } = theme;
  const foreground = palette.midground.hex;
  const background = palette.background.hex;
  const border =
    colorOverrides?.border ??
    `color-mix(in srgb, ${foreground} 16%, ${background})`;

  return {
    content: {
      backgroundColor: background,
      color: foreground,
      borderColor: border,
    },
    title: { color: colorOverrides?.primary ?? foreground },
    description: {
      color:
        colorOverrides?.mutedForeground ??
        `color-mix(in srgb, ${foreground} 68%, ${background})`,
    },
    divider: { borderColor: border },
  };
}

function PreviewLoader({ label }: { label: string }) {
  return <div className="boltz-route-loader" role="status" aria-busy="true" aria-live="polite">
    <div className="boltz-loader-card">
      <div className="boltz-loader-mark" aria-hidden="true">
        <BoltzmannHexLogo />
      </div>
      <div className="boltz-loader-copy">
        <span className="boltz-loader-label">{label}</span>
        <span className="boltz-loader-bar" aria-hidden="true" />
      </div>
    </div>
  </div>;
}




function getPreviewKind(mime: string, file: OutputFileReference): string {
  if (/^(?:image\/(?:png|jpeg|gif|webp|bmp|avif)|audio\/|video\/)/.test(mime)) {
    return mime.split('/')[0];
  }
  if (mime === 'application/pdf') {
    return 'pdf';
  }
  if (/scoring/i.test(file.path) && /json/i.test(file.path)) {
    return 'retrosynthesis';
  }
  if(/pdb/i.test(file.path)){
    return 'pdb';
  }
  if(/sdf/i.test(file.path)){
    return 'sdf';
  }
  if(/csv/i.test(file.path)){
    return 'csv';
  }
  return 'text';
}

function FilePreview({ file, scope }: { file: OutputFileReference; scope: OutputFileScope }) {
  const { profile, sessionId } = scope;
  const [preview, setPreview] = useState<{ text?: string; url?: string; kind?: string; error?: string;blob?:any } | null>(null);
  useEffect(() => {
    const abort = new AbortController();
    let url = '';
    void api.readFile(file.path, abort.signal, { profile, sessionId }, MAX_PREVIEW_BYTES).then(value => {
      if (abort.signal.aborted) return;
      const data = value.data_url.slice(value.data_url.indexOf(',') + 1);
      const bytes = Uint8Array.from(atob(data), char => char.charCodeAt(0));
      const mime = value.mime_type;
      const kind = getPreviewKind(mime, file);
      if (kind === 'text' || kind === 'retrosynthesis') {
        const text = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
        if (text.includes('\0')) throw new Error('This format has no browser preview. Use Download to open it with a suitable application.');
        setPreview({ text: kind === 'retrosynthesis' ? text : text.slice(0, 64000) + (text.length > 64000 ? '\n… Preview truncated. Download for the complete file.' : ''), kind });
        return;
      }
      url = URL.createObjectURL(new Blob([bytes], { type: mime }));
      if (kind === 'pdb' || kind === 'sdf') {
        const text = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
        setPreview({ url, kind, blob: text });
        return;
      }
      if (kind === 'csv') {
        const text = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
        if (/,/.test(text) && /\r?\n/.test(text.trim())) {
          setPreview({ url, kind, blob: new Blob([bytes], { type: mime }) });
        } else {
          URL.revokeObjectURL(url);
          url = '';
          setPreview({ text: text.slice(0, 64000), kind: 'text' });
        }
        return;
      }
      setPreview({ url, kind });
    }).catch(error => { if (!abort.signal.aborted) setPreview({ error: errorMessage(error) }); });
    return () => { abort.abort(); if (url) URL.revokeObjectURL(url); };
  }, [file.name, file.path, profile, sessionId]);
  // if (structureFormat(file.name)) return <Suspense fallback={<p>Loading structure…</p>}>
  //   <StructureViewport source={{ name: file.name, path: file.path, profile: scope.profile, sessionId: scope.sessionId }} />
  // </Suspense>;
  if (!preview) return <PreviewLoader label="Loading preview…" />;
  if (preview.error) return <p role="alert">Preview unavailable: {preview.error} You can still use Download.</p>;
  if (preview.kind === 'image') return <img src={preview.url} alt={file.name} className="max-h-[65vh] max-w-full object-contain" />;
  if (preview.kind === 'audio') return <audio src={preview.url} controls />;
  if (preview.kind === 'video') return <video src={preview.url} controls className="max-h-[65vh] max-w-full" />;
  if (preview.kind === 'pdf') return <iframe src={preview.url} title={file.name} sandbox="" className={`h-[65vh] ${VIEWER_WIDTH}`} />;
   if (preview.kind === 'retrosynthesis') return <Suspense fallback={<PreviewLoader label="Loading retrosynthesis tree…" />}>
    <div className={VIEWER_WIDTH}><D3tree Data={preview.text} Preview /></div>
  </Suspense>;
  if(preview.kind === 'pdb' || preview.kind === 'sdf') return <Suspense fallback={<PreviewLoader label="Loading protein viewer…" />}>
    <div className={VIEWER_WIDTH}><PorteineViewer storagelink={preview.blob} ext={preview.kind} /></div>
  </Suspense>;
  if(preview.kind === 'csv') return <Suspense fallback={<PreviewLoader label="Loading CSV viewer…" />}>
    <div className={VIEWER_WIDTH}><CsvDataViewer blob={preview.blob || ''} /></div>
  </Suspense>;
  return <pre className={`max-h-[65vh] ${VIEWER_WIDTH} overflow-auto whitespace-pre-wrap break-words text-xs`}>{preview.text}</pre>;
}

const OUTPUT_CHIP_CLASS = 'inline-flex max-w-full flex-wrap items-center gap-0.5 rounded-lg border border-[var(--boltz-border)] bg-transparent px-1.5 py-0.5 align-middle font-mono text-[11px] text-[var(--boltz-text)] transition-colors hover:border-[var(--boltz-border-strong)]';
const OUTPUT_ACTION_CLASS = 'inline-flex items-center gap-1 rounded px-1.5 py-px text-[10.5px] font-sans font-medium text-[var(--boltz-text-secondary)] no-underline transition-colors hover:bg-[var(--boltz-purple-tint-subtle)] hover:text-[var(--boltz-text)] cursor-pointer disabled:opacity-50';
const VIEWER_SCROLL_BTN_CLASS = 'inline-flex h-7 w-7 items-center justify-center rounded-lg border border-[var(--boltz-border)] bg-[var(--boltz-surface-pill)] text-[var(--boltz-text-secondary)] transition-colors hover:border-[var(--boltz-purple)] hover:bg-[var(--boltz-purple-tint-subtle)] hover:text-[var(--boltz-text)] cursor-pointer';

function OutputPreviewDialog({
  file,
  scope,
  open,
  onOpenChange,
  onDownload,
  busy,
  error,
}: {
  file: OutputFileReference;
  scope: OutputFileScope;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onDownload: () => void;
  busy: boolean;
  error: string;
}) {
  const { theme } = useTheme();
  const dialogThemeStyles = getDialogThemeStyles(theme);
  const scrollContainerRef = useRef<HTMLDivElement>(null);

  function scrollPreview(deltaX: number) {
    const container = scrollContainerRef.current;
    if (!container) return;
    const gridViewport = container.querySelector<HTMLElement>('.ag-body-horizontal-scroll-viewport, .ag-center-cols-viewport');
    const target = gridViewport && gridViewport.scrollWidth > gridViewport.clientWidth ? gridViewport : container;
    if (typeof target.scrollBy === 'function') {
      target.scrollBy({ left: deltaX, behavior: 'smooth' });
    } else {
      target.scrollLeft += deltaX;
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex max-h-[90vh] w-fit max-w-[92vw] flex-col" style={dialogThemeStyles.content}>
        <DialogHeader className="shrink-0">
          <DialogTitle style={dialogThemeStyles.title}>{file.name}</DialogTitle>
          <DialogDescription style={dialogThemeStyles.description}>{file.path}</DialogDescription>
        </DialogHeader>
        <div ref={scrollContainerRef} className="relative min-h-0 flex-1 overflow-auto rounded-xl">
          <FilePreview file={file} scope={scope} />
        </div>
        <DialogFooter className="shrink-0 flex flex-wrap items-center gap-2 border-t border-midground/15" style={dialogThemeStyles.divider}>
          <div className="mr-auto flex items-center gap-1.5">
            <button type="button" className={VIEWER_SCROLL_BTN_CLASS} aria-label="Scroll left" title="Scroll left" onClick={() => scrollPreview(-300)}>
              <ChevronLeft size={14} aria-hidden="true" />
            </button>
            <button type="button" className={VIEWER_SCROLL_BTN_CLASS} aria-label="Scroll right" title="Scroll right" onClick={() => scrollPreview(300)}>
              <ChevronRight size={14} aria-hidden="true" />
            </button>
          </div>
          {error && <span role="alert" className="text-destructive text-xs">{error}</span>}
          <Button type="button" onClick={onDownload} disabled={busy}>
            <Download size={12} />{busy ? 'Checking…' : 'Download complete file'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function OutputFile({ file, scope, variant = 'pill' }: { file: OutputFileReference; scope: OutputFileScope; variant?: 'pill' | 'row' }) {
  return <FileActions key={`${scope.profile}:${scope.sessionId || ''}:${file.path}`} file={file} scope={scope} variant={variant} />;
}

function FileActions({ file, scope, variant = 'pill' }: { file: OutputFileReference; scope: OutputFileScope; variant?: 'pill' | 'row' }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function download() {
    setBusy(true); setError('');
    try { await downloadOutputFile(file, scope); } catch (cause) { setError(errorMessage(cause)); }
    finally { setBusy(false); }
  }
  const filesUrl = outputFilesLink(file, scope);
  if (variant === 'row') {
    return (
      <span className="inline-flex min-w-0 max-w-full items-center gap-2 font-mono text-[13px] text-[var(--boltz-text)]" title={file.path}>
        <FileTypeIcon name={file.name} size={15} />
        <button type="button" className="min-w-0 truncate font-medium text-[var(--boltz-text)] hover:text-[var(--boltz-purple-soft)] cursor-pointer text-left" onClick={() => setOpen(true)}>{file.name}</button>
        <button type="button" className="inline-flex shrink-0 items-center gap-1 rounded-md border border-[var(--boltz-border)] bg-[var(--boltz-surface-pill)] px-2 py-0.5 font-sans text-[11px] font-medium text-[var(--boltz-text-secondary)] transition-colors hover:border-[var(--boltz-purple)] hover:bg-[var(--boltz-purple-tint-subtle)] hover:text-[var(--boltz-text)] cursor-pointer" title={`Preview ${file.name}`} onClick={() => setOpen(true)}><Eye size={12} aria-hidden="true" />Preview</button>
        <Link className="inline-flex shrink-0 items-center rounded-md p-1 text-[var(--boltz-text-tertiary)] transition-colors hover:bg-[var(--boltz-purple-tint-subtle)] hover:text-[var(--boltz-purple-soft)]" to={filesUrl} aria-label={`Show ${file.name} in Files`} title="Highlight in Files"><FolderOpen size={12} aria-hidden="true" /></Link>
        {error && <span role="alert" className="text-destructive text-xs">{error}</span>}
        {open && <OutputPreviewDialog file={file} scope={scope} open={open} onOpenChange={setOpen} onDownload={() => void download()} busy={busy} error={error} />}
      </span>
    );
  }
  return <span className={OUTPUT_CHIP_CLASS} title={file.path}>
    <FileTypeIcon name={file.name} size={12} />
    <button type="button" className="break-all font-semibold text-[var(--boltz-text)] hover:text-[var(--boltz-purple-soft)] cursor-pointer" onClick={() => setOpen(true)}>{file.name}</button>
    <span aria-hidden="true" className="mx-0.5 h-3 w-px bg-[var(--boltz-border)]" />
    <button type="button" className={OUTPUT_ACTION_CLASS} title={`Preview ${file.name}`} onClick={() => setOpen(true)}><Eye size={11} aria-hidden="true" />Preview</button>
    <button type="button" className={OUTPUT_ACTION_CLASS} aria-label={`Download ${file.name}`} title={`Download ${file.name}`} onClick={() => void download()} disabled={busy}><Download size={11} aria-hidden="true" />{busy ? 'Checking…' : 'Download'}</button>
    <Link className={OUTPUT_ACTION_CLASS} to={filesUrl}><FolderOpen size={11} aria-hidden="true" />Show in Files</Link>
    {error && <span role="alert" className="text-destructive">{error}</span>}
    {open && <OutputPreviewDialog file={file} scope={scope} open={open} onOpenChange={setOpen} onDownload={() => void download()} busy={busy} error={error} />}
  </span>;
}

export function OutviewFile({ file, scope, Opens, showInFiles = false }: { file: OutputFileReference; scope: OutputFileScope; Opens: boolean; showInFiles?: boolean }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function download() {
    setBusy(true); setError('');
    try { await downloadOutputFile(file, scope); } catch (cause) { setError(errorMessage(cause)); }
    finally { setBusy(false); }
  }

  useEffect(() => {
    if (Opens) {
      setOpen(true);
    }
  }, [Opens]);
  return <span className={OUTPUT_CHIP_CLASS} title={file.path}>
    <FileTypeIcon name={file.name} size={12} />
    <button type="button" className="break-all font-semibold text-[var(--boltz-text)] hover:text-[var(--boltz-purple-soft)] cursor-pointer" onClick={() => setOpen(true)}>{file.name}</button>
    <span aria-hidden="true" className="mx-0.5 h-3 w-px bg-[var(--boltz-border)]" />
    <button type="button" className={OUTPUT_ACTION_CLASS} title={`Preview ${file.name}`} onClick={() => setOpen(true)}><Eye size={11} aria-hidden="true" />Preview</button>
    <button type="button" className={OUTPUT_ACTION_CLASS} title={`Download ${file.name}`} onClick={() => void download()} disabled={busy}><Download size={11} aria-hidden="true" />{busy ? 'Checking…' : 'Download'}</button>
    {showInFiles && <Link className={OUTPUT_ACTION_CLASS} to={outputFilesLink(file, scope)}><FolderOpen size={11} aria-hidden="true" />Show in Files</Link>}
    {open && <OutputPreviewDialog file={file} scope={scope} open={open} onOpenChange={setOpen} onDownload={() => void download()} busy={busy} error={error} />}
  </span>;
}
