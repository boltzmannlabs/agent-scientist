import React, { useState, useEffect, useRef, useMemo } from "react";
import { AgGridReact } from "ag-grid-react";
import "ag-grid-community/styles/ag-grid.css";
import "ag-grid-community/styles/ag-theme-alpine.css";
import {
  Button,
  Typography,
  Box,
  Stack,
  Pagination,
  TextField,
  InputAdornment,
} from "@mui/material";
import SearchIcon from "@mui/icons-material/Search";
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
  const { theme } = useTheme();
  const [allRows, setAllRows] = useState([]);
  const [columnDefs, setColumnDefs] = useState([]);
  const [page, setPage] = useState(1);
  const [selectedRows, setSelectedRows] = useState([]);
  const [quickFilterText, setQuickFilterText] = useState("");
  const gridRef = useRef();
  const gridThemeStyle = useMemo(() => {
    const palette = theme.palette;
    const colors = theme.colorOverrides;
    const primary = colors?.primary ?? palette.midground.hex;

    return {
      "--ag-background-color": palette.background.hex,
      "--ag-foreground-color": palette.midground.hex,
      "--ag-header-background-color": colors?.card ?? palette.background.hex,
      "--ag-header-foreground-color": colors?.cardForeground ?? palette.midground.hex,
      "--ag-odd-row-background-color": colors?.secondary ?? palette.background.hex,
      "--ag-row-hover-color": `color-mix(in srgb, ${colors?.accent ?? primary} 10%, transparent)`,
      "--ag-border-color":
        colors?.border ??
        `color-mix(in srgb, ${palette.midground.hex} 16%, ${palette.background.hex})`,
      "--ag-input-focus-border-color": primary,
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
            floatingFilter: true,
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

  const defaultColDef = useMemo(
    () => ({
      editable: false,
      sortable: true,
      filter: true,
      floatingFilter: true,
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
        bgcolor: theme.palette.background.hex,
        color: theme.palette.midground.hex,
      }}
    >
      {/* Header & Toolbar */}
      {/* <Stack
        direction={{ xs: "column", sm: "row" }}
        justifyContent="space-between"
        alignItems={{ xs: "stretch", sm: "center" }}
        spacing={1.5}
        sx={{ mb: 1.5, flexShrink: 0 }}
      >
        <Typography variant="h5" sx={{ fontWeight: 600 }}>
          CSV Data Table
        </Typography>

        <Stack direction="row" spacing={1.5} alignItems="center">
          <TextField
            size="small"
            placeholder="Search all columns..."
            value={quickFilterText}
            onChange={(e) => setQuickFilterText(e.target.value)}
            sx={{ minWidth: 240 }}
            InputProps={{
              startAdornment: (
                <InputAdornment position="start">
                  <SearchIcon fontSize="small" />
                </InputAdornment>
              ),
            }}
          />

          <Button
            variant="contained"
            color="secondary"
            onClick={handleDownload}
            disabled={selectedRows.length === 0}
            sx={{ whiteSpace: "nowrap" }}
          >
            Download Selected ({selectedRows.length})
          </Button>
        </Stack>
      </Stack> */}

     
      <Box
        className="ag-theme-alpine"
        sx={{
          flex: 1,
          minHeight: 0,
          width: "100%",
        }}
        style={gridThemeStyle}
      >
        <AgGridReact
          ref={gridRef}
          rowData={paginatedRows}
          columnDefs={columnDefs}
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