import React, { useState, useEffect, useRef, useMemo } from "react";
import { AgGridReact } from "ag-grid-react";
import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import {
  Typography,
  Box,
  Stack,
  Pagination,
  TextField,
  InputAdornment,
  IconButton,
  Tooltip,
} from "@mui/material";
import SearchIcon from "@mui/icons-material/Search";
import FilterListIcon from "@mui/icons-material/FilterList";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import MoleculeStructure from "@/components/Custom_boltz_components/synthectic_routes/RDkit/MoleculeStructure";
import { useTheme } from "@/themes";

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
  const [allRows, setAllRows] = useState([]);
  const [columnDefs, setColumnDefs] = useState([]);
  const [page, setPage] = useState(1);
  const [selectedRows, setSelectedRows] = useState([]);
  const [quickFilterText, setQuickFilterText] = useState("");
  const [showFilters, setShowFilters] = useState(false);
  const gridRef = useRef();
  const gridContainerRef = useRef(null);
  const gridThemeStyle = useMemo(() => {
    const palette = theme.palette;
    const colors = theme.colorOverrides;
    const primary = colors?.primary ?? palette.midground.hex;

    return {
      colorScheme: colorMode === "light" ? "light" : "dark",
      "--ag-background-color": palette.background.hex,
      "--ag-foreground-color": palette.midground.hex,
      "--ag-header-background-color": colors?.card ?? palette.background.hex,
      "--ag-header-foreground-color": colors?.cardForeground ?? palette.midground.hex,
      "--ag-control-panel-background-color": colors?.card ?? palette.background.hex,
      "--ag-subheader-background-color": colors?.card ?? palette.background.hex,
      "--ag-odd-row-background-color": colors?.secondary ?? palette.background.hex,
      "--ag-row-hover-color": `color-mix(in srgb, ${colors?.accent ?? primary} 10%, transparent)`,
      "--ag-selected-row-background-color": `color-mix(in srgb, ${primary} 16%, transparent)`,
      "--ag-border-color":
        colors?.border ??
        `color-mix(in srgb, ${palette.midground.hex} 16%, ${palette.background.hex})`,
      "--ag-input-border-color":
        colors?.border ??
        `color-mix(in srgb, ${palette.midground.hex} 22%, ${palette.background.hex})`,
      "--ag-input-focus-border-color": primary,
      "--ag-alpine-active-color": primary,
      "--ag-wrapper-border-radius": "14px",
      "--ag-font-family": "var(--boltz-font-sans, inherit)",
    };
  }, [theme]);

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
    const container = gridContainerRef.current;
    if (!container) return;
    const viewport =
      container.querySelector(".ag-body-horizontal-scroll-viewport") ||
      container.querySelector(".ag-center-cols-viewport");
    if (!viewport) return;
    if (typeof viewport.scrollBy === "function") {
      viewport.scrollBy({ left: deltaX, behavior: "smooth" });
    } else {
      viewport.scrollLeft += deltaX;
    }
  };

  const toggleFilters = () => {
    setShowFilters((prev) => {
      if (prev) {
        setQuickFilterText("");
        gridRef.current?.api?.setFilterModel?.(null);
      }
      return !prev;
    });
  };

  const defaultColDef = useMemo(
    () => ({
      editable: false,
      sortable: true,
      filter: true,
      floatingFilter: showFilters,
      resizable: true,
      flex: 1,
    }),
    [showFilters]
  );

  const visibleColumnDefs = useMemo(
    () => columnDefs.map((col) => ({ ...col, floatingFilter: showFilters })),
    [columnDefs, showFilters]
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
        bgcolor: theme.palette.background.hex,
        color: theme.palette.midground.hex,
      }}
    >
      <Stack
        direction={{ xs: "column", sm: "row" }}
        justifyContent="space-between"
        alignItems={{ xs: "stretch", sm: "center" }}
        spacing={1.5}
        sx={{ mb: 1.5, flexShrink: 0 }}
      >
        <Typography variant="body2" sx={{ color: "text.secondary", fontWeight: 500 }}>
          {allRows.length} {allRows.length === 1 ? "row" : "rows"} · {columnDefs.length} columns
        </Typography>

        <Stack direction="row" spacing={1} alignItems="center">
          {showFilters && (
            <TextField
              size="small"
              autoFocus
              placeholder="Search all columns…"
              value={quickFilterText}
              onChange={(e) => setQuickFilterText(e.target.value)}
              sx={{
                minWidth: 220,
                "& .MuiOutlinedInput-root": {
                  color: theme.palette.midground.hex,
                  borderRadius: "10px",
                  "& fieldset": {
                    borderColor: theme.colorOverrides?.border ?? "rgba(148, 163, 184, 0.3)",
                  },
                  "&:hover fieldset": {
                    borderColor: theme.colorOverrides?.primary ?? theme.palette.midground.hex,
                  },
                },
                "& .MuiInputBase-input::placeholder": {
                  opacity: 0.7,
                },
              }}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start">
                    <SearchIcon fontSize="small" sx={{ color: theme.palette.midground.hex, opacity: 0.65 }} />
                  </InputAdornment>
                ),
              }}
            />
          )}

          <Tooltip title="Scroll table left">
            <IconButton
              size="small"
              aria-label="Scroll table left"
              onClick={() => scrollTableHorizontally(-280)}
              sx={{
                border: "1px solid",
                borderColor: theme.colorOverrides?.border ?? "rgba(148, 163, 184, 0.3)",
                borderRadius: "10px",
                color: theme.palette.midground.hex,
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
                borderColor: theme.colorOverrides?.border ?? "rgba(148, 163, 184, 0.3)",
                borderRadius: "10px",
                color: theme.palette.midground.hex,
                p: 0.75,
              }}
            >
              <ChevronRightIcon fontSize="small" />
            </IconButton>
          </Tooltip>

          <Tooltip title={showFilters ? "Hide filters" : "Filter columns"}>
            <IconButton
              size="small"
              aria-label={showFilters ? "Hide filters" : "Filter columns"}
              aria-pressed={showFilters}
              onClick={toggleFilters}
              sx={{
                border: "1px solid",
                borderColor: showFilters
                  ? (theme.colorOverrides?.primary ?? theme.palette.midground.hex)
                  : (theme.colorOverrides?.border ?? "rgba(148, 163, 184, 0.3)"),
                borderRadius: "10px",
                color: showFilters
                  ? (theme.colorOverrides?.primary ?? theme.palette.midground.hex)
                  : theme.palette.midground.hex,
                bgcolor: showFilters
                  ? `color-mix(in srgb, ${theme.colorOverrides?.primary ?? theme.palette.midground.hex} 14%, transparent)`
                  : "transparent",
                p: 0.75,
              }}
            >
              <FilterListIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        </Stack>
      </Stack>

     
      <Box
        ref={gridContainerRef}
        className="ag-theme-alpine"
        sx={{
          flex: 1,
          minHeight: 0,
          width: "100%",
          borderRadius: "14px",
          overflow: "hidden",
          border: "1px solid",
          borderColor: theme.colorOverrides?.border ?? "rgba(148, 163, 184, 0.28)",
        }}
        style={gridThemeStyle}
      >
        <AgGridReact
          ref={gridRef}
          rowData={paginatedRows}
          columnDefs={visibleColumnDefs}
          defaultColDef={defaultColDef}
          quickFilterText={quickFilterText}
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
              color: theme.palette.midground.hex,
            },
            "& .MuiPaginationItem-root.Mui-selected": {
              color: theme.colorOverrides?.primaryForeground ?? "#ffffff",
              backgroundColor: theme.colorOverrides?.primary ?? theme.palette.midground.hex,
            },
            "& .MuiPaginationItem-root.Mui-selected:hover": {
              backgroundColor: theme.colorOverrides?.primary ?? theme.palette.midground.hex,
            },
          }}
        />
      </Box>
    </Box>
  );
};

export default CsvDataViewer;