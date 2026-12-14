import React, { useState, useEffect, useRef, useMemo } from "react";
import { AgGridReact } from "ag-grid-react";
import { AllCommunityModule, ModuleRegistry } from "ag-grid-community";
import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";

ModuleRegistry.registerModules([AllCommunityModule]);
import {
  Typography,
  Box,
  Stack,
  Pagination,
  IconButton,
  Tooltip,
} from "@mui/material";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import MoleculeStructure from "@/components/Custom_boltz_components/synthectic_routes/RDkit/MoleculeStructure";
import { useTheme } from "@/themes";
import { getViewerThemeTokens } from "@/lib/viewer-theme";

const parseCsvLine = (line) => {
  const result = [];
  let current = "";
  let inQuotes = false;

  for (let i = 0; i < line.length; i++) {
    const char = line[i];
    if (char === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i++;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (char === "," && !inQuotes) {
      result.push(current.trim());
      current = "";
    } else {
      current += char;
    }
  }
  result.push(current.trim());
  return result;
};

const parseCsvText = (text) => {
  const lines = text.split(/\r?\n/).filter((line) => line.trim() !== "");
  if (lines.length === 0) return { headers: [], rows: [] };

  const headers = parseCsvLine(lines[0]).filter(
    (header) => header !== "_rowIndex" && header !== "isEdited"
  );

  const rows = lines.slice(1).map((line) => {
    const values = parseCsvLine(line);
    const row = {};
    headers.forEach((header, idx) => {
      const rawVal = values[idx] ?? "";
      row[header] = rawVal !== "" && !isNaN(rawVal) ? Number(rawVal) : rawVal;
    });
    return row;
  });

  return { headers, rows };
};

const CsvDataViewer = ({ blob, rowsPerPage = 100 }) => {
  const { theme, colorMode } = useTheme();
  const tokens = useMemo(() => getViewerThemeTokens(theme, colorMode), [theme, colorMode]);
  const [allRows, setAllRows] = useState([]);
  const [columnDefs, setColumnDefs] = useState([]);
  const [page, setPage] = useState(1);
  const [selectedRows, setSelectedRows] = useState([]);
  const gridRef = useRef();
  const gridContainerRef = useRef(null);
  const gridThemeStyle = useMemo(() => {
    const primary = tokens.primary;

    return {
      colorScheme: tokens.isDark ? "dark" : "light",
      "--ag-background-color": tokens.bg,
      "--ag-foreground-color": tokens.text,
      "--ag-secondary-foreground-color": tokens.textMuted,
      "--ag-header-background-color": tokens.surface,
      "--ag-header-foreground-color": tokens.text,
      "--ag-panel-background-color": tokens.surface,
      "--ag-menu-background-color": tokens.surface,
      "--ag-tooltip-background-color": tokens.surface,
      "--ag-control-panel-background-color": tokens.surface,
      "--ag-subheader-background-color": tokens.surface,
      "--ag-odd-row-background-color": tokens.surfaceAlt,
      "--ag-row-hover-color": tokens.hoverBg,
      "--ag-selected-row-background-color": tokens.accentBg,
      "--ag-border-color": tokens.border,
      "--ag-secondary-border-color": tokens.border,
      "--ag-input-border-color": tokens.borderStrong,
      "--ag-input-focus-border-color": primary,
      "--ag-disabled-foreground-color": tokens.textMuted,
      "--ag-chip-background-color": tokens.surfaceAlt,
      "--ag-input-disabled-background-color": tokens.surfaceAlt,
      "--ag-alpine-active-color": primary,
      "--ag-wrapper-border-radius": "14px",
      "--ag-font-family": "var(--boltz-font-sans, inherit)",
    };
  }, [tokens]);

  useEffect(() => {
    let isCancelled = false;

    const processBlob = async () => {
      if (!blob) {
        setAllRows([]);
        setColumnDefs([]);
        setSelectedRows([]);
        setPage(1);
        return;
      }


      try {
        const text = blob instanceof Blob ? await blob.text() : String(blob);
        if (isCancelled) return;

        const { headers, rows } = parseCsvText(text);
        setAllRows(rows);
        setSelectedRows([]);
        setPage(1);

        const firstRow = rows[0] || {};
        const cols = headers.map((key) => {
          const isNumeric =
            firstRow[key] !== "" &&
            firstRow[key] !== undefined &&
            !isNaN(firstRow[key]);
          const isSmiles = key.toLowerCase() === "smiles";

          return {
            headerName: key,
            field: key,
            editable: false,
            sortable: true,
            filter: isNumeric ? "agNumberColumnFilter" : "agTextColumnFilter",
            floatingFilter: false,
            minWidth: isSmiles ? 220 : 140,
            ...(isSmiles && {
              cellRenderer: (params) => (
                <MoleculeStructure
                  svgMode={true}
                  width={190}
                  height={150}
                  className="structure-example-canvas-caffeine"
                  structure={params.value}
                />
              ),
            }),
          };
        });

        // if (cols.length > 0) {
        //   cols.unshift({
        //     headerName: "",
        //     checkboxSelection: true,
        //     headerCheckboxSelection: true,
        //     width: 50,
        //     minWidth: 50,
        //     maxWidth: 50,
        //     pinned: "left",
        //     filter: false,
        //     floatingFilter: false,
        //     sortable: false,
        //     resizable: false,
        //   });
        // }

        setColumnDefs(cols);
      } catch (error) {
        console.error("Error reading CSV blob:", error);
      }
    };

    processBlob();

    return () => {
      isCancelled = true;
    };
  }, [blob]);

  const scrollTableHorizontally = (deltaX) => {
    const api = gridRef.current?.api;
    const cols = api?.getAllDisplayedColumns?.() ?? [];
    const range = api?.getHorizontalPixelRange?.();

    if (api && cols.length > 0 && range) {
      const unpinned = cols.filter((col) => !col.isPinned?.());
      if (deltaX > 0) {
        const targetRight = range.right + deltaX;
        const nextCol =
          unpinned.find((col) => {
            const colRight = (col.getLeft() ?? 0) + col.getActualWidth();
            return colRight > range.right + 2 && colRight >= targetRight;
          }) ?? unpinned.find((col) => (col.getLeft() ?? 0) + col.getActualWidth() > range.right + 2);
        if (nextCol) {
          api.ensureColumnVisible(nextCol, "end");
          return;
        }
      } else {
        const targetLeft = Math.max(0, range.left + deltaX);
        const reversed = [...unpinned].reverse();
        const prevCol =
          reversed.find((col) => {
            const colLeft = col.getLeft() ?? 0;
            return colLeft < range.left - 2 && colLeft <= targetLeft;
          }) ?? reversed.find((col) => (col.getLeft() ?? 0) < range.left - 2);
        if (prevCol) {
          api.ensureColumnVisible(prevCol, "start");
          return;
        }
      }
    }

    const container = gridContainerRef.current;
    if (!container) return;
    const candidates = [
      container.querySelector(".ag-center-cols-viewport"),
      container.querySelector(".ag-body-horizontal-scroll-viewport"),
    ];
    const viewport =
      candidates.find((el) => el && el.scrollWidth > el.clientWidth) ||
      candidates.find(Boolean);
    if (!viewport) return;
    if (typeof viewport.scrollBy === "function") {
      viewport.scrollBy({ left: deltaX, behavior: "smooth" });
    } else {
      viewport.scrollLeft += deltaX;
    }
  };

  const defaultColDef = useMemo(
    () => ({
      editable: false,
      sortable: true,
      filter: true,
      floatingFilter: false,
      resizable: true,
      flex: 1,
    }),
    []
  );

  const hasSmilesColumn = useMemo(
    () => columnDefs.some((col) => col.field?.toLowerCase() === "smiles"),
    [columnDefs]
  );

  const totalPages = Math.max(1, Math.ceil(allRows.length / rowsPerPage));

  const paginatedRows = useMemo(() => {
    const startIndex = (page - 1) * rowsPerPage;
    return allRows.slice(startIndex, startIndex + rowsPerPage);
  }, [allRows, page, rowsPerPage]);

  const onSelectionChanged = () => {
    if (!gridRef.current?.api) return;
    const selectedNodes = gridRef.current.api.getSelectedNodes();
    setSelectedRows(selectedNodes.map((node) => node.data));
  };

//   const handleDownload = () => {
//     if (selectedRows.length === 0) {
//       alert("No rows selected for download!");
//       return;
//     }

//     const headers = Object.keys(selectedRows[0]);
//     const escapeCsvValue = (val) => {
//       const str = String(val ?? "");
//       return str.includes(",") || str.includes('"') || str.includes("\n")
//         ? `"${str.replace(/"/g, '""')}"`
//         : str;
//     };

//     const csvContent = [
//       headers.join(","),
//       ...selectedRows.map((row) =>
//         headers.map((header) => escapeCsvValue(row[header])).join(",")
//       ),
//     ].join("\n");

//     const downloadBlob = new Blob([csvContent], { type: "text/csv" });
//     const link = document.createElement("a");
//     link.href = URL.createObjectURL(downloadBlob);
//     link.download = "selected_rows.csv";
//     document.body.appendChild(link);
//     link.click();
//     document.body.removeChild(link);
//     URL.revokeObjectURL(link.href);
//   };

  return (
    <Box
      sx={{
        width: "100%",
        height: "60vh",
        minHeight: 450,
        display: "flex",
        flexDirection: "column",
        boxSizing: "border-box",
        p: 2,
        overflow: "hidden",
        bgcolor: tokens.bg,
        color: tokens.text,
      }}
    >
      <Stack
        direction={{ xs: "column", sm: "row" }}
        justifyContent="space-between"
        alignItems={{ xs: "stretch", sm: "center" }}
        spacing={1.5}
        sx={{ mb: 1.5, flexShrink: 0 }}
      >
        <Typography variant="body2" sx={{ color: tokens.textMuted, fontWeight: 500 }}>
          {allRows.length} {allRows.length === 1 ? "row" : "rows"} · {columnDefs.length} columns
        </Typography>

        <Stack direction="row" spacing={1} alignItems="center">
          <Tooltip title="Scroll table left">
            <IconButton
              size="small"
              aria-label="Scroll table left"
              onClick={() => scrollTableHorizontally(-280)}
              sx={{
                border: "1px solid",
                borderColor: tokens.border,
                borderRadius: "10px",
                bgcolor: tokens.surface,
                color: tokens.text,
                "&:hover": { bgcolor: tokens.hoverBg, borderColor: tokens.primary },
                p: 0.75,
              }}
            >
              <ChevronLeftIcon fontSize="small" />
            </IconButton>
          </Tooltip>

          <Tooltip title="Scroll table right">
            <IconButton
              size="small"
              aria-label="Scroll table right"
              onClick={() => scrollTableHorizontally(280)}
              sx={{
                border: "1px solid",
                borderColor: tokens.border,
                borderRadius: "10px",
                bgcolor: tokens.surface,
                color: tokens.text,
                "&:hover": { bgcolor: tokens.hoverBg, borderColor: tokens.primary },
                p: 0.75,
              }}
            >
              <ChevronRightIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        </Stack>
      </Stack>

     
      <Box
        ref={gridContainerRef}
        className={tokens.isDark ? "ag-theme-alpine-dark" : "ag-theme-alpine"}
        sx={{
          flex: 1,
          minHeight: 0,
          width: "100%",
          borderRadius: "14px",
          overflow: "hidden",
          border: "1px solid",
          borderColor: tokens.border,
        }}
        style={gridThemeStyle}
      >
        <AgGridReact
          ref={gridRef}
          theme="legacy"
          rowData={paginatedRows}
          columnDefs={columnDefs}
          defaultColDef={defaultColDef}
          rowSelection="multiple"
          suppressMenuHide={true}
          getRowHeight={() => (hasSmilesColumn ? 165 : 42)}
          onSelectionChanged={onSelectionChanged}
        />
      </Box>

     
      <Box
        sx={{
          flexShrink: 0,
          width: "100%",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          pt: 1.5,
        }}
      >
        <Pagination
          count={totalPages}
          page={page}
          onChange={(_, value) => setPage(value)}
          color="primary"
          shape="rounded"
          showFirstButton
          showLastButton
          sx={{
            "& .MuiPaginationItem-root": {
              color: tokens.text,
            },
            "& .MuiPaginationItem-root:hover": {
              backgroundColor: tokens.hoverBg,
            },
            "& .MuiPaginationItem-ellipsis": {
              color: tokens.textMuted,
            },
            "& .MuiPaginationItem-root.Mui-disabled": {
              color: tokens.textMuted,
              opacity: 0.45,
            },
            "& .MuiPaginationItem-root.Mui-selected": {
              color: tokens.primaryForeground,
              backgroundColor: tokens.primary,
            },
            "& .MuiPaginationItem-root.Mui-selected:hover": {
              backgroundColor: tokens.primary,
            },
          }}
        />
      </Box>
    </Box>
  );
};

export default CsvDataViewer;