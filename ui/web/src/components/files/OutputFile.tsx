import { lazy, Suspense, useEffect, useState } from 'react';
import { Link } from 'react-router';
import { Download, FileIcon, FolderOpen } from 'lucide-react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@sci/ui/ui/components/dialog';
import { Button } from '@sci/ui/ui/components/button';
import { api } from '@/lib/api';
import { errorMessage } from '@/lib/api-error';
import { downloadOutputFile, outputFilesLink, type OutputFileReference, type OutputFileScope } from '@/lib/output-files';
import CsvDataViewer from '@/components/Custom_boltz_components/csv_viewer/csv_viewer';
import { BoltzmannHexLogo } from '@/components/boltzmann-ui/BoltzmannHexLogo';
import { useTheme, type DashboardTheme } from '@/themes';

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

      console.log('preview kind:', kind, 'mime:', mime, 'file path:', file.path);
      if (kind === 'text' || kind === 'retrosynthesis') {
        const text = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
        if (text.includes('\0')) throw new Error('This format has no browser preview. Use Download to open it with a suitable application.');
        setPreview({ text: kind === 'retrosynthesis' ? text : text.slice(0, 64000) + (text.length > 64000 ? '\n… Preview truncated. Download for the complete file.' : ''), kind });
        return;
      }
      url = URL.createObjectURL(new Blob([bytes], { type: mime }));
      if (kind === 'pdb' || kind === 'sdf') {
        const text = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
        console.log('PDB/SDF preview text length:', text.length);
        setPreview({ url, kind, blob: text });
        return;
      }
      if (kind === 'csv') {
        setPreview({ url, kind, blob: new Blob([bytes], { type: mime }) });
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

export function OutputFile({ file, scope }: { file: OutputFileReference; scope: OutputFileScope }) {
  return <FileActions key={`${scope.profile}:${scope.sessionId || ''}:${file.path}`} file={file} scope={scope} />;
}

function FileActions({ file, scope }: { file: OutputFileReference; scope: OutputFileScope }) {
  const { theme } = useTheme();
  const dialogThemeStyles = getDialogThemeStyles(theme);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function download() {
    setBusy(true); setError('');
    try { await downloadOutputFile(file, scope); } catch (cause) { setError(errorMessage(cause)); }
    finally { setBusy(false); }
  }
  return <span className="inline-flex max-w-full flex-wrap items-center gap-2 rounded-[9px] border border-[var(--boltz-purple)] bg-[var(--boltz-purple-tint)] px-2.5 py-1.5 align-middle font-mono text-[11.5px] text-[var(--boltz-text)]" title={file.path}>
    <FileIcon size={13} aria-hidden="true" className="text-[var(--boltz-purple-soft)] shrink-0" />
    <button type="button" className="break-all font-semibold text-[var(--boltz-text)] hover:underline cursor-pointer" onClick={() => void download()} disabled={busy}>{file.name}</button>
    <button type="button" className="text-[11px] text-[var(--boltz-text-secondary)] hover:text-[var(--boltz-text)] underline cursor-pointer" onClick={() => setOpen(true)}>Preview</button>
    <button type="button" className="inline-flex items-center gap-1 text-[11px] text-[var(--boltz-text-secondary)] hover:text-[var(--boltz-text)] underline cursor-pointer" aria-label={`Download ${file.name}`} onClick={() => void download()} disabled={busy}><Download size={12} />{busy ? 'Checking…' : 'Download'}</button>
    <Link className="inline-flex items-center gap-1 text-[11px] text-[var(--boltz-text-secondary)] hover:text-[var(--boltz-text)] underline" to={outputFilesLink(file, scope)}><FolderOpen size={12} />Show in Files</Link>
    {error && <span role="alert" className="text-destructive">{error}</span>}
    {open && <Dialog open onOpenChange={setOpen}><DialogContent className="flex max-h-[90vh] w-fit max-w-[92vw] flex-col" style={dialogThemeStyles.content}>
      <DialogHeader className="shrink-0"><DialogTitle style={dialogThemeStyles.title}>{file.name}</DialogTitle><DialogDescription style={dialogThemeStyles.description}>{file.path}</DialogDescription></DialogHeader>
      <div className="relative min-h-0 flex-1 overflow-auto">
        <FilePreview file={file} scope={scope} />
      </div>
        <DialogFooter className="shrink-0 border-t border-midground/15" style={dialogThemeStyles.divider}>
        {/* <Button type="button" onClick={() => void download()} disabled={busy}>
          <Download size={12} />{busy ? 'Checking…' : 'Download complete file'}
        </Button> */}
      </DialogFooter>
    </DialogContent></Dialog>}
  </span>;
}

export function OutviewFile({ file, scope, Opens }: { file: OutputFileReference; scope: OutputFileScope, Opens: boolean }) {
  const { theme } = useTheme();
  const dialogThemeStyles = getDialogThemeStyles(theme);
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
  return <span className="inline-flex max-w-full flex-wrap items-center gap-2 rounded-[9px] border border-[var(--boltz-purple)] bg-[var(--boltz-purple-tint)] px-2.5 py-1.5 align-middle font-mono text-[11.5px] text-[var(--boltz-text)]" title={file.path}>
    <button type="button" className="break-all font-semibold text-[var(--boltz-text)] hover:underline cursor-pointer" onClick={() => setOpen(true)}>{file.name}</button>
    {open && <Dialog open onOpenChange={setOpen}><DialogContent className="flex max-h-[90vh] w-fit max-w-[92vw] flex-col" style={dialogThemeStyles.content}>
      <DialogHeader className="shrink-0"><DialogTitle style={dialogThemeStyles.title}>{file.name}</DialogTitle><DialogDescription style={dialogThemeStyles.description}>{file.path}</DialogDescription></DialogHeader>
      <div className="relative min-h-0 flex-1 overflow-auto">
        <FilePreview file={file} scope={scope} />
      </div>
    <DialogFooter className="shrink-0 border-t border-midground/15" style={dialogThemeStyles.divider}>
        {error && <span role="alert" className="text-destructive">{error}</span>}
        {/* <Button type="button" onClick={() => void download()} disabled={busy}>
          <Download size={12} />{busy ? 'Checking…' : 'Download complete file'}
        </Button> */}
      </DialogFooter>
    </DialogContent>
    </Dialog>}
  </span>;
}
