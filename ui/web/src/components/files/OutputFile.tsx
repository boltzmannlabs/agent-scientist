import { lazy, Suspense, useEffect, useState } from 'react';
import { Link } from 'react-router';
import { Download, Eye, FolderOpen } from 'lucide-react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@sci/ui/ui/components/dialog';
import { Button } from '@sci/ui/ui/components/button';
import { api } from '@/lib/api';
import { errorMessage } from '@/lib/api-error';
import { downloadOutputFile, outputFilesLink, type OutputFileReference, type OutputFileScope } from '@/lib/output-files';
import { BoltzmannHexLogo } from '@/components/boltzmann-ui/BoltzmannHexLogo';
import { FileTypeIcon } from './FileTypeIcon';
import { useTheme, type DashboardTheme } from '@/themes';
import type { ColorMode } from '@/themes/context';
import { getViewerThemeTokens } from '@/lib/viewer-theme';
import SVG_viewer from '@/components/Custom_boltz_components/svg_viewer/svg_viewer';

const CsvDataViewer = lazy(() => import('@/components/Custom_boltz_components/csv_viewer/csv_viewer'));
const D3tree = lazy(() => import('@/components/Custom_boltz_components/synthectic_routes/D3tree'));
const PorteineViewer = lazy(() => import('@/components/Custom_boltz_components/protein_viewers/MolstarComp'));
const MAX_PREVIEW_BYTES = 20 * 1024 * 1024;
const VIEWER_WIDTH = 'w-[75vw]';

function getDialogThemeStyles(theme: DashboardTheme, colorMode: ColorMode) {
  const tokens = getViewerThemeTokens(theme, colorMode);

  return {
    content: {
      backgroundColor: tokens.bg,
      color: tokens.text,
      borderColor: tokens.border,
    },
    title: { color: tokens.text },
    description: { color: tokens.textMuted },
    divider: { borderColor: tokens.border },
    pre: {
      backgroundColor: tokens.surfaceAlt,
      color: tokens.text,
      borderColor: tokens.border,
    },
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
  const fileName = (file.name || file.path.split(/[\\/]/).pop() || '').toLowerCase();
  if (/scoring/i.test(fileName) && /\.json$/i.test(fileName)) {
    return 'retrosynthesis';
  }
  if (mime === 'application/pdf') {
    return 'pdf';
  }
  if (/\.pdb$/i.test(fileName)) {
    return 'pdb';
  }
  if (/\.sdf$/i.test(fileName)) {
    return 'sdf';
  }
  if (/\.csv$/i.test(fileName)) {
    return 'csv';
  }
  if (/\.svg$/i.test(fileName)) {
    return 'svg';
  }
  return 'text';
}

function FilePreview({
  file,
  scope,
  preStyle,
}: {
  file: OutputFileReference;
  scope: OutputFileScope;
  preStyle?: React.CSSProperties;
}) {
  const { profile, sessionId } = scope;
  const [preview, setPreview] = useState<{ text?: string; url?: string; kind?: string; error?: string; blob?: string | Blob } | null>(null);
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
      if (kind === 'svg') {
        setPreview({ url, kind, blob: new Blob([bytes], { type: mime }) });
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
  if (!preview) return <PreviewLoader label="Loading preview…" />;
  if (preview.error) return <p role="alert">Preview unavailable: {preview.error} You can still use Download.</p>;
  if (preview.kind === 'image') return <img src={preview.url} alt={file.name} className="max-h-[65vh] max-w-full object-contain" />;
  if (preview.kind === 'svg') return <SVG_viewer blob={preview.blob||null} />;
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
  return <pre style={preStyle} className={`max-h-[65vh] ${VIEWER_WIDTH} overflow-auto whitespace-pre-wrap break-words rounded-xl border p-4 text-xs leading-relaxed`}>{preview.text}</pre>;
}

const OUTPUT_CHIP_CLASS = 'inline-flex max-w-full flex-wrap items-center gap-0.5 rounded-lg border border-[var(--boltz-border)] bg-transparent px-1.5 py-0.5 align-middle font-mono text-[11px] text-[var(--boltz-text)] transition-colors hover:border-[var(--boltz-border-strong)]';
const OUTPUT_ACTION_CLASS = 'inline-flex items-center gap-1 rounded px-1.5 py-px text-[10.5px] font-sans font-medium text-[var(--boltz-text-secondary)] no-underline transition-colors hover:bg-[var(--boltz-purple-tint-subtle)] hover:text-[var(--boltz-text)] cursor-pointer disabled:opacity-50';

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
  const { theme, colorMode } = useTheme();
  const dialogThemeStyles = getDialogThemeStyles(theme, colorMode);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex max-h-[90vh] w-fit max-w-[92vw] flex-col" style={dialogThemeStyles.content}>
        <DialogHeader className="shrink-0">
          <DialogTitle style={dialogThemeStyles.title}>{file.name}</DialogTitle>
          <DialogDescription style={dialogThemeStyles.description}>{file.path}</DialogDescription>
        </DialogHeader>
        <div className="relative min-h-0 flex-1 overflow-auto rounded-xl">
          <FilePreview file={file} scope={scope} preStyle={dialogThemeStyles.pre} />
        </div>
        <DialogFooter className="shrink-0 border-t border-midground/15" style={dialogThemeStyles.divider}>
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
  const { theme, colorMode } = useTheme();
  const dialogThemeStyles = getDialogThemeStyles(theme, colorMode);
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
  const filesUrl = outputFilesLink(file, scope);
  return <span className="inline-flex max-w-full flex-wrap items-center gap-2 rounded-[9px] border border-[var(--boltz-purple)] bg-[var(--boltz-purple-tint)] px-2.5 py-1.5 align-middle font-mono text-[11.5px] text-[var(--boltz-text)]" title={file.path}>
    <button type="button" className="break-all font-semibold text-[var(--boltz-text)] hover:underline cursor-pointer" onClick={() => setOpen(true)}>{file.name}</button>
    {showInFiles && <Link className="inline-flex items-center gap-1 text-[11px] text-[var(--boltz-text-secondary)] hover:text-[var(--boltz-text)] underline" to={filesUrl} aria-label={`Show ${file.name} in Files`}><FolderOpen size={12} aria-hidden="true" />Show in Files</Link>}
    {open && <Dialog open onOpenChange={setOpen}><DialogContent className="flex max-h-[90vh] w-fit max-w-[92vw] flex-col" style={dialogThemeStyles.content}>
      <DialogHeader className="shrink-0"><DialogTitle style={dialogThemeStyles.title}>{file.name}</DialogTitle><DialogDescription style={dialogThemeStyles.description}>{file.path}</DialogDescription></DialogHeader>
      <div className="relative min-h-0 flex-1 overflow-auto">
        <FilePreview file={file} scope={scope} preStyle={dialogThemeStyles.pre} />
      </div>
      <DialogFooter className="shrink-0 border-t border-midground/15" style={dialogThemeStyles.divider}>
        {error && <span role="alert" className="text-destructive text-xs">{error}</span>}
        <Button type="button" onClick={() => void download()} disabled={busy}>
          <Download size={12} />{busy ? 'Checking…' : 'Download complete file'}
        </Button>
      </DialogFooter>
    </DialogContent>
    </Dialog>}
  </span>;
}
