// Выборочная сборка ECharts 6.1.0: ядро + нужные графики и компоненты (CONTRACTS.md §10.4).
import * as echarts from 'echarts/core';
import { MapChart, BarChart, LineChart, ScatterChart, PieChart, SankeyChart } from 'echarts/charts';
import {
  GeoComponent, GridComponent, TooltipComponent, LegendComponent, VisualMapComponent,
  TitleComponent, DatasetComponent, MarkLineComponent, DataZoomComponent
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

echarts.use([
  MapChart, BarChart, LineChart, ScatterChart, PieChart, SankeyChart,
  GeoComponent, GridComponent, TooltipComponent, LegendComponent, VisualMapComponent,
  TitleComponent, DatasetComponent, MarkLineComponent, DataZoomComponent,
  CanvasRenderer
]);

export * from 'echarts/core';
