import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { BarChart, PieChart, LineChart } from 'echarts/charts'
import {
  GridComponent, TooltipComponent, LegendComponent, MarkLineComponent,
  DataZoomComponent, TitleComponent,
} from 'echarts/components'

use([
  CanvasRenderer, BarChart, PieChart, LineChart,
  GridComponent, TooltipComponent, LegendComponent, MarkLineComponent,
  DataZoomComponent, TitleComponent,
])
