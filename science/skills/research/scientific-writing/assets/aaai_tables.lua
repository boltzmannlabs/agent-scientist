-- Pandoc emits longtable by default, which cannot run in the AAAI two-column layout.
local function inline_text(blocks)
  local paragraph = pandoc.Plain(pandoc.utils.blocks_to_inlines(blocks))
  return (pandoc.write(pandoc.Pandoc({paragraph}), 'latex'):gsub('%s+$', ''))
end

local function append_rows(lines, rows)
  for _, row in ipairs(rows) do
    local cells = {}
    for _, cell in ipairs(row.cells) do
      if cell.row_span ~= 1 or cell.col_span ~= 1 then
        error('AAAI export requires tables with one row and column per cell')
      end
      table.insert(cells, inline_text(cell.contents))
    end
    table.insert(lines, table.concat(cells, ' & ') .. [[ \\]])
  end
end

function Table(element)
  local columns = #element.colspecs
  local column = [[>{\raggedright\arraybackslash}p{\dimexpr\columnwidth/]] ..
    columns .. [[-2\tabcolsep\relax}]]
  local lines = {[=[\begin{table}[t]]=], [[\centering]]}
  local caption = inline_text(element.caption.long)
  if caption ~= '' then
    table.insert(lines, [[\caption{]] .. caption .. '}')
  end
  table.insert(lines, [[\begin{tabular}{]] .. string.rep(column, columns) .. '}')
  table.insert(lines, [[\toprule]])
  append_rows(lines, element.head.rows)
  if #element.head.rows > 0 then
    table.insert(lines, [[\midrule]])
  end
  for _, body in ipairs(element.bodies) do
    append_rows(lines, body.head)
    append_rows(lines, body.body)
  end
  append_rows(lines, element.foot.rows)
  for _, line in ipairs({[[\bottomrule]], [[\end{tabular}]], [[\end{table}]]}) do
    table.insert(lines, line)
  end
  return pandoc.RawBlock('latex', table.concat(lines, '\n'))
end
