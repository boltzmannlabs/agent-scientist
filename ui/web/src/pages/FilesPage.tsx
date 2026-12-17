import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type DragEvent as ReactDragEvent,
} from "react";
import { useSearchParams } from 'react-router';
import { useProfileScope } from '@/contexts/useProfileScope';
import { OutputFile } from '@/components/files/OutputFile';
import { downloadOutputFile, outputFileReference } from '@/lib/output-files';
import {
  ArrowUp,
  Download,
  FileIcon,
  Folder,
  FolderOpen,
  FolderPlus,
  RefreshCw,
  Search,
  Trash2,
  Upload,
} from "lucide-react";
import { Badge } from "@sci/ui/ui/components/badge";
import { Button } from "@sci/ui/ui/components/button";
import { Card, CardContent } from "@sci/ui/ui/components/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@sci/ui/ui/components/dialog";
import { Input } from "@sci/ui/ui/components/input";
import { Spinner } from "@sci/ui/ui/components/spinner";
import { Toast } from "@sci/ui/ui/components/toast";
import { useToast } from "@sci/ui/hooks/use-toast";
import { DeleteConfirmDialog } from "@/components/DeleteConfirmDialog";
import { usePageHeader } from "@/contexts/usePageHeader";
import { api } from "@/lib/api";
import type { ManagedFileEntry, ManagedFilesResponse, ManagedSearchResponse } from "@/lib/api";
import { PluginSlot } from "@/plugins";
import { errorMessage } from "@/lib/api-error";
import { OpenLocalStructure, StructureButton } from '@/components/structure/StructurePreview';
import { structureFormat } from '@/lib/structure-source';

const DATE_FORMAT = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

function joinPath(base: string, name: string): string {
  const cleanName = name.trim().replace(/^[\\/]+/, "");
  if (!cleanName) return base;
  const separator = base.includes("\\") && !base.includes("/") ? "\\" : "/";
  if (!base || base.endsWith("/") || base.endsWith("\\")) return `${base}${cleanName}`;
  return `${base}${separator}${cleanName}`;
}

function formatBytes(size: number | null): string {
  if (size === null) return "-";
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  if (size < 1024 * 1024 * 1024) return `${(size / (1024 * 1024)).toFixed(1)} MB`;
  return `${(size / (1024 * 1024 * 1024)).toFixed(1)} GB`;
}

function displayPath(path: string | null | undefined): string {
  return path?.trim() || "Files";
}

function transferHasFiles(event: ReactDragEvent<HTMLElement>): boolean {
  return Array.from(event.dataTransfer.types).includes("Files");
}

export default function FilesPage() {
  const [params] = useSearchParams();
  const { profile, currentProfile } = useProfileScope();
  const owningProfile = profile || currentProfile;
  const sessionId = params.get('session_id') || undefined;
  const scope = { profile: owningProfile, sessionId };
  const linkedPath = params.get('path') || undefined;
  const selectedFile = params.get('file');
  const selectedName = selectedFile && !selectedFile.startsWith('/') && !/^[a-z]:/i.test(selectedFile)
    ? outputFileReference(selectedFile, undefined, true)?.name : undefined;
  const requestId = useRef(0);
  const { toast, showToast } = useToast();
  const { setAfterTitle, setEnd } = usePageHeader();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const dragDepthRef = useRef(0);
  const [currentPath, setCurrentPath] = useState<string | undefined>(undefined);
  const [pathInput, setPathInput] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState<ManagedSearchResponse | null>(null);
  const [searching, setSearching] = useState(false);
  const [listing, setListing] = useState<ManagedFilesResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [draggingFiles, setDraggingFiles] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [folderName, setFolderName] = useState("");
  const [pendingDelete, setPendingDelete] = useState<ManagedFileEntry | null>(null);
  const [error, setError] = useState<string | null>(null);

  const activePath = listing?.path ?? currentPath ?? "";
  const canChangePath = listing?.can_change_path ?? false;
  const canUpload = Boolean(activePath) && !uploading && !listing?.read_only;
  const headerPath = displayPath(listing?.locked_root ?? listing?.path ?? currentPath);

  const load = useCallback(
    async (path?: string) => {
      const id = ++requestId.current;
      setLoading(true);
      setError(null);
      try {
        const result = await api.listFiles(path, { profile: owningProfile, sessionId });
        if (id !== requestId.current) return;
        setListing(result);
        setCurrentPath(result.path);
        setPathInput(result.path);
      } catch (e) {
        if (id === requestId.current) setError(errorMessage(e));
      } finally {
        if (id === requestId.current) setLoading(false);
      }
    },
    [owningProfile, sessionId],
  );

  useEffect(() => {
    // Existing dashboard data pages fetch from effects; keep this local and explicit
    // until the shared lint profile is updated for async page loaders.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setListing(null);
    void load(linkedPath);
    return () => {
      // This is a request generation counter, not a captured DOM handle.
      // eslint-disable-next-line react-hooks/exhaustive-deps
      requestId.current++;
    };
  }, [load, linkedPath]);

  useEffect(() => {
    if (!selectedFile || !listing) return;
    const row = document.querySelector<HTMLElement>('[data-file-path][data-highlighted="true"]');
    row?.scrollIntoView?.({ block: 'nearest' });
  }, [listing, selectedFile]);

  useEffect(() => {
    setAfterTitle(
      <Badge tone="outline" className="max-w-[22rem] truncate text-xs" title={headerPath}>
        {headerPath}
      </Badge>,
    );
    setEnd(
      <div className="flex items-center gap-2">
        <Button
          ghost
          size="icon"
          type="button"
          onClick={() => void load(currentPath)}
          disabled={loading}
          aria-label="Refresh files"
        >
          {loading ? <Spinner /> : <RefreshCw />}
        </Button>
      </div>,
    );
    return () => {
      setAfterTitle(null);
      setEnd(null);
    };
  }, [headerPath, load, loading, currentPath, setAfterTitle, setEnd]);

  const openDirectory = (entry: ManagedFileEntry) => {
    if (entry.is_directory) {
      setSearch(null);
      void load(entry.path);
    }
  };

  const goToPath = async () => {
    const nextPath = pathInput.trim();
    if (!nextPath) {
      showToast("Path required", "error");
      return;
    }
    setSearch(null);
    await load(nextPath);
  };

  const runSearch = async () => {
    const query = searchInput.trim();
    if (!query) {
      showToast("Search text required", "error");
      return;
    }
    setSearching(true);
    try {
      const result = await api.searchFiles(query, activePath || undefined, { profile: owningProfile, sessionId });
      setSearch(result);
    } catch (e) {
      showToast(`Search failed: ${errorMessage(e)}`, "error");
    } finally {
      setSearching(false);
    }
  };

  const clearSearch = () => {
    setSearch(null);
    setSearchInput("");
  };

  const createDirectory = async () => {
    const name = folderName.trim();
    if (!activePath) {
      showToast("Directory unavailable", "error");
      return;
    }
    if (!name) {
      showToast("Folder name required", "error");
      return;
    }
    setCreating(true);
    try {
      await api.createDirectory(joinPath(activePath, name));
      setFolderName("");
      setCreateDialogOpen(false);
      showToast("Folder created", "success");
      await load(activePath);
    } catch (e) {
      showToast(`Create failed: ${errorMessage(e)}`, "error");
    } finally {
      setCreating(false);
    }
  };

  const uploadFiles = async (files: FileList | null) => {
    if (!files?.length) return;
    setUploading(true);
    try {
      for (const file of Array.from(files)) {
        await api.uploadFile(joinPath(activePath, file.name), file, true);
      }
      showToast(`${files.length} file${files.length === 1 ? "" : "s"} uploaded`, "success");
      await load(activePath);
    } catch (e) {
      showToast(`Upload failed: ${errorMessage(e)}`, "error");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDragEnter = (event: ReactDragEvent<HTMLElement>) => {
    if (!canUpload || !transferHasFiles(event)) return;
    event.preventDefault();
    dragDepthRef.current += 1;
    setDraggingFiles(true);
  };

  const handleDragOver = (event: ReactDragEvent<HTMLElement>) => {
    if (!canUpload || !transferHasFiles(event)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
  };

  const handleDragLeave = (event: ReactDragEvent<HTMLElement>) => {
    if (!canUpload || !transferHasFiles(event)) return;
    event.preventDefault();
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
    if (dragDepthRef.current === 0) {
      setDraggingFiles(false);
    }
  };

  const handleDrop = (event: ReactDragEvent<HTMLElement>) => {
    if (!canUpload) return;
    event.preventDefault();
    dragDepthRef.current = 0;
    setDraggingFiles(false);
    void uploadFiles(event.dataTransfer.files);
  };

  const downloadFile = async (entry: ManagedFileEntry) => {
    if (entry.is_directory) return;
    try {
      await downloadOutputFile(entry, scope);
    } catch (e) {
      showToast(`Download failed: ${errorMessage(e)}`, "error");
    }
  };

  const confirmDelete = async () => {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      await api.deleteFile(pendingDelete.path, pendingDelete.is_directory);
      showToast("Deleted", "success");
      setPendingDelete(null);
      if (search) {
        const result = await api.searchFiles(search.query, search.path, { profile: owningProfile, sessionId });
        setSearch(result);
      } else {
        await load(activePath);
      }
    } catch (e) {
      showToast(`Delete failed: ${errorMessage(e)}`, "error");
    } finally {
      setDeleting(false);
    }
  };

  const renderRow = (entry: ManagedFileEntry, selected: boolean, readOnly = Boolean(listing?.read_only)) => (
              <div
                key={entry.path}
                data-file-path={entry.path}
                data-highlighted={selected || undefined}
                className={`grid min-w-[42rem] grid-cols-[minmax(12rem,1fr)_7rem_10rem_9rem] items-center gap-3 border-b border-border/60 px-4 py-2 text-sm last:border-b-0 hover:bg-background/35 ${selected ? 'bg-primary/10 ring-1 ring-inset ring-primary/40' : ''}`}
              >
                {entry.is_directory ? <button
                  type="button"
                  onClick={() => (entry.is_directory ? openDirectory(entry) : void downloadFile(entry))}
                  className="flex min-w-0 items-center gap-2 text-left font-mono text-foreground"
                >
                  {entry.is_directory ? (
                    <Folder className="h-4 w-4 shrink-0 text-warning" />
                  ) : (
                    <FileIcon className="h-4 w-4 shrink-0 text-text-tertiary" />
                  )}
                  <span className="truncate">{entry.name}</span>
                </button> : <OutputFile file={entry} scope={scope} variant="row" />}
                <span className="text-xs tabular-nums text-text-secondary">{formatBytes(entry.size)}</span>
                <span className="truncate text-xs text-text-secondary">
                  {entry.mtime > 0 && Number.isFinite(entry.mtime) ? DATE_FORMAT.format(entry.mtime * 1000) : "-"}
                </span>
                <span className="flex justify-end gap-1">
                  {entry.is_directory ? (
                    <Button
                      ghost
                      size="icon"
                      type="button"
                      onClick={() => openDirectory(entry)}
                      aria-label={`Open ${entry.name}`}
                    >
                      <FolderOpen />
                    </Button>
                  ) : (
                    <Button
                      ghost
                      size="icon"
                      type="button"
                      onClick={() => void downloadFile(entry)}
                      aria-label={`Download ${entry.name}`}
                    >
                      <Download />
                    </Button>
                  )}
                  {!entry.is_directory && structureFormat(entry.name) && <StructureButton source={{ name: entry.name, path: entry.path, profile: owningProfile, sessionId }} label="3D" />}
                  <Button
                    ghost
                    size="icon"
                    type="button"
                    onClick={() => setPendingDelete(entry)}
                    aria-label={`Delete ${entry.name}`}
                    disabled={readOnly}
                    className="text-destructive hover:text-destructive"
                  >
                    <Trash2 />
                  </Button>
                </span>
              </div>
  );

  return (
    <div className="flex min-w-0 max-w-full flex-col gap-4">
      <Toast toast={toast} />
      <PluginSlot name="files:top" />
      <input
        ref={fileInputRef}
        type="file"
        multiple
        className="hidden"
        onChange={(event) => void uploadFiles(event.currentTarget.files)}
      />

      <div className="boltz-files-toolbar flex min-w-0 flex-wrap items-center gap-2.5">
        {canChangePath ? (
          <form
            className="flex min-w-0 flex-1 basis-64 items-center gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              void goToPath();
            }}
          >
            <Input
              value={pathInput}
              onChange={(event) => setPathInput(event.target.value)}
              aria-label="Path"
              placeholder="Path"
              className="h-9 min-w-0 flex-1 font-mono"
            />
            <Button type="submit" size="sm" outlined className="boltz-files-toolbar-btn shrink-0 uppercase">
              Go
            </Button>
          </form>
        ) : (
          <div className="min-w-0 flex-1 truncate font-mono text-sm text-text-secondary" title={activePath}>
            {activePath}
          </div>
        )}
        <form
          className="flex min-w-0 flex-1 basis-52 items-center gap-2 sm:flex-initial"
          onSubmit={(event) => {
            event.preventDefault();
            void runSearch();
          }}
        >
          <Input
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            aria-label="Search files"
            placeholder="Search files by name"
            className="h-9 w-full min-w-0 sm:w-52"
          />
          <Button type="submit" size="sm" outlined className="boltz-files-toolbar-btn shrink-0 uppercase" prefix={searching ? <Spinner /> : <Search />}>
            Search
          </Button>
        </form>
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <OpenLocalStructure />
          <Button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={!canUpload}
            size="sm"
            outlined
            className="boltz-files-toolbar-btn shrink-0 uppercase"
            prefix={uploading ? <Spinner /> : <Upload />}
          >
            Upload
          </Button>
          <Button
            type="button"
            onClick={() => setCreateDialogOpen(true)}
            disabled={!activePath || listing?.read_only}
            size="sm"
            outlined
            className="boltz-files-toolbar-btn shrink-0 uppercase"
            prefix={<FolderPlus />}
          >
            Create
          </Button>
        </div>
      </div>

      <button
        type="button"
        onClick={() => canUpload && fileInputRef.current?.click()}
        onDragEnter={handleDragEnter}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        disabled={!canUpload}
        aria-label="Upload files"
        className={`flex min-h-20 w-full min-w-0 items-center justify-between gap-4 border border-dashed px-4 py-3 text-left transition ${
          draggingFiles
            ? "border-primary bg-primary/10 text-foreground"
            : "border-border bg-background/20 text-text-secondary hover:border-text-tertiary hover:bg-background/35"
        } disabled:cursor-not-allowed disabled:opacity-60`}
      >
        <span className="flex min-w-0 items-center gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center border border-border bg-background/45 text-text-tertiary">
            {uploading ? <Spinner /> : <Upload className="h-4 w-4" />}
          </span>
          <span className="min-w-0">
            <span className="block text-sm font-semibold uppercase tracking-[0.08em] text-foreground">
              {uploading ? "Uploading" : draggingFiles ? "Release to upload" : "Drop files here"}
            </span>
            <span className="block truncate font-mono text-xs text-text-secondary" title={activePath}>
              {activePath || "Loading"}
            </span>
          </span>
        </span>
        <span className="hidden shrink-0 text-xs font-semibold uppercase tracking-[0.08em] text-text-tertiary sm:block">
          Choose files
        </span>
      </button>

      {search ? (
        <Card className="min-w-0 max-w-full overflow-hidden">
          <CardContent className="overflow-x-auto p-0">
            <div className="flex min-w-0 flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-2 text-sm">
              <span className="min-w-0 truncate text-text-secondary">
                {search.entries.length} result{search.entries.length === 1 ? "" : "s"} for “{search.query}” in
                {' '}
                <span className="font-mono" title={search.path}>{search.path}</span>
                {search.truncated && ' — showing the first matches only'}
              </span>
              <Button ghost size="sm" type="button" onClick={clearSearch}>Clear search</Button>
            </div>
            {search.entries.length === 0 ? (
              <div className="py-12 text-center text-sm text-muted-foreground">No matches</div>
            ) : search.entries.map((entry) => renderRow(entry, false, Boolean(search.read_only)))}
          </CardContent>
        </Card>
      ) : (
      <Card className="min-w-0 max-w-full overflow-hidden">
        <CardContent className="overflow-x-auto p-0">
          {error && (
            <div className="border-b border-destructive/20 bg-destructive/10 p-3 text-sm text-destructive">
              {error}
            </div>
          )}

          <div className="grid min-w-[42rem] grid-cols-[minmax(12rem,1fr)_7rem_10rem_9rem] items-center gap-3 border-b border-border px-4 py-2 text-xs font-semibold uppercase tracking-[0.08em] text-text-tertiary">
            <span>Name</span>
            <span>Size</span>
            <span>Modified</span>
            <span className="text-right">Actions</span>
          </div>

          {listing?.parent && (
            <button
              type="button"
              onClick={() => void load(listing.parent ?? undefined)}
              className="grid w-full min-w-[42rem] grid-cols-[minmax(12rem,1fr)_7rem_10rem_9rem] items-center gap-3 border-b border-border/60 px-4 py-2 text-left text-sm transition hover:bg-background/40"
            >
              <span className="flex min-w-0 items-center gap-2 font-mono text-text-secondary">
                <ArrowUp className="h-4 w-4 shrink-0 text-text-tertiary" />
                ..
              </span>
              <span />
              <span />
              <span />
            </button>
          )}

          {loading && !listing ? (
            <div className="flex items-center justify-center gap-2 py-12 text-sm text-muted-foreground">
              <Spinner />
              Loading files...
            </div>
          ) : listing && listing.entries.length === 0 ? (
            <div className="py-12 text-center text-sm text-muted-foreground">No files</div>
          ) : (
            listing?.entries.map((entry) => renderRow(
              entry,
              entry.path === selectedFile || entry.name === selectedName || entry.path === listing.highlight,
            ))
          )}
        </CardContent>
      </Card>
      )}

      <PluginSlot name="files:bottom" />

      <Dialog
        open={createDialogOpen}
        onOpenChange={(open) => {
          if (creating) return;
          setCreateDialogOpen(open);
          if (!open) setFolderName("");
        }}
      >
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>Create folder</DialogTitle>
            <DialogDescription>
              Target: {activePath || "Loading"}
            </DialogDescription>
          </DialogHeader>
          <div className="p-4">
            <Input
              autoFocus
              value={folderName}
              onChange={(event) => setFolderName(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") void createDirectory();
              }}
              placeholder="Folder name"
              disabled={creating}
            />
          </div>
          <DialogFooter>
            <Button
              type="button"
              outlined
              onClick={() => {
                setCreateDialogOpen(false);
                setFolderName("");
              }}
              disabled={creating}
            >
              Cancel
            </Button>
            <Button
              type="button"
              onClick={() => void createDirectory()}
              disabled={creating}
              prefix={creating ? <Spinner /> : <FolderPlus />}
            >
              Create
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <DeleteConfirmDialog
        open={Boolean(pendingDelete)}
        loading={deleting}
        onCancel={() => setPendingDelete(null)}
        onConfirm={() => void confirmDelete()}
        title={pendingDelete ? `Delete ${pendingDelete.name}?` : "Delete item?"}
        description={
          pendingDelete?.is_directory
            ? "This removes the folder and everything inside it."
            : "This removes the file."
        }
      />
    </div>
  );
}