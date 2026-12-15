import {initializeExportHeader} from './offline-header.mjs';
initializeExportHeader();
// Read-only collection controls. Reuse the library's theme and thumbnail treatment.
import {initializeTheme,subscribeTheme,thumbnailImage} from './theme.mjs';
const previews=JSON.parse(document.getElementById('collection-previews').textContent);
initializeTheme();
function drawPreviews(){for(const img of document.querySelectorAll('.library-thumbnail')){const svg=previews[img.dataset.preview];if(svg)img.src=thumbnailImage(svg,document);}}
drawPreviews();subscribeTheme(drawPreviews);
// Preserve the report order supplied to the exporter.
for(const time of document.querySelectorAll('time[datetime]')){const date=new Date(time.dateTime);time.textContent='Updated '+new Intl.DateTimeFormat(undefined,{day:'numeric',month:'short',...(date.getFullYear()!==new Date().getFullYear()?{year:'numeric'}:{})}).format(date);}
