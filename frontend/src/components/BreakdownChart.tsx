import { Empty, Segmented } from 'antd'
import { useEffect, useMemo, useState } from 'react'

import type { DashboardBreakdown } from '../types/dashboard'

export type ChartType = 'list' | 'pie' | 'donut' | 'bar'

const chartTypeOptions: Array<{ value: ChartType; label: string }> = [
  { value: 'list', label: 'List' },
  { value: 'pie', label: 'Pie' },
  { value: 'donut', label: 'Donut' },
  { value: 'bar', label: 'Bar' },
]

const chartColors = [
  '#1677ff',
  '#52c41a',
  '#faad14',
  '#f5222d',
  '#722ed1',
  '#13c2c2',
  '#fa8c16',
  '#eb2f96',
  '#a0d911',
  '#2f54eb',
]

function polarToCartesian(cx: number, cy: number, radius: number, angleDegrees: number) {
  const angleRadians = ((angleDegrees - 90) * Math.PI) / 180
  return {
    x: cx + radius * Math.cos(angleRadians),
    y: cy + radius * Math.sin(angleRadians),
  }
}

function slicePath(cx: number, cy: number, radius: number, startAngle: number, endAngle: number) {
  const start = polarToCartesian(cx, cy, radius, endAngle)
  const end = polarToCartesian(cx, cy, radius, startAngle)
  const largeArc = endAngle - startAngle <= 180 ? 0 : 1
  return `M ${cx} ${cy} L ${start.x} ${start.y} A ${radius} ${radius} 0 ${largeArc} 1 ${end.x} ${end.y} Z`
}

function ringPath(
  cx: number,
  cy: number,
  outerRadius: number,
  innerRadius: number,
  startAngle: number,
  endAngle: number,
) {
  const largeArc = endAngle - startAngle <= 180 ? 0 : 1
  const startOuter = polarToCartesian(cx, cy, outerRadius, startAngle)
  const endOuter = polarToCartesian(cx, cy, outerRadius, endAngle)
  const endInner = polarToCartesian(cx, cy, innerRadius, endAngle)
  const startInner = polarToCartesian(cx, cy, innerRadius, startAngle)
  return [
    `M ${startOuter.x} ${startOuter.y}`,
    `A ${outerRadius} ${outerRadius} 0 ${largeArc} 1 ${endOuter.x} ${endOuter.y}`,
    `L ${endInner.x} ${endInner.y}`,
    `A ${innerRadius} ${innerRadius} 0 ${largeArc} 0 ${startInner.x} ${startInner.y}`,
    'Z',
  ].join(' ')
}

function truncatedLabel(label: string, limit = 12): string {
  return label.length > limit ? `${label.slice(0, limit - 1)}…` : label
}

interface BreakdownChartProps {
  id: string
  data: DashboardBreakdown[]
  total: number
}

interface Slice {
  label: string
  count: number
  startAngle: number
  endAngle: number
  color: string
}

function ChartLegend({ data, total }: { data: DashboardBreakdown[]; total: number }) {
  return (
    <div className="breakdown-chart-legend">
      {data.map((item, index) => (
        <div className="breakdown-chart-legend-item" key={item.label}>
          <span className="breakdown-chart-swatch" style={{ background: chartColors[index % chartColors.length] }} />
          <span>{item.label}</span>
          <span className="breakdown-chart-legend-count">
            {item.count}
            {total ? ` · ${Math.round((item.count / total) * 100)}%` : ''}
          </span>
        </div>
      ))}
    </div>
  )
}

function PieChart({ slices, donut }: { slices: Slice[]; donut: boolean }) {
  const cx = 150
  const cy = 78
  const outerRadius = donut ? 62 : 70
  const innerRadius = donut ? 34 : 0
  return (
    <svg
      viewBox="0 0 300 156"
      className="breakdown-chart-svg"
      role="img"
      aria-label={donut ? 'Donut chart' : 'Pie chart'}
    >
      {slices.length === 1 ? (
        <circle
          cx={cx}
          cy={cy}
          r={outerRadius}
          fill={slices[0].color}
          stroke="#fff"
          strokeWidth={1}
        />
      ) : (
        slices.map((slice) => (
          <path
            key={slice.label}
            d={donut
              ? ringPath(cx, cy, outerRadius, innerRadius, slice.startAngle, slice.endAngle)
              : slicePath(cx, cy, outerRadius, slice.startAngle, slice.endAngle)}
            fill={slice.color}
            stroke="#fff"
            strokeWidth={1}
          >
            <title>{`${slice.label}: ${slice.count}`}</title>
          </path>
        ))
      )}
      {donut && (
        <text x={cx} y={cy} textAnchor="middle" dominantBaseline="central" className="breakdown-chart-total">
          {slices.reduce((sum, slice) => sum + slice.count, 0)}
        </text>
      )}
    </svg>
  )
}

function BarChart({ data }: { data: DashboardBreakdown[] }) {
  const width = 300
  const height = 156
  const paddingTop = 18
  const paddingBottom = 22
  const maximum = Math.max(...data.map((item) => item.count), 1)
  const slot = width / data.length
  const barWidth = Math.min(34, slot * 0.55)
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="breakdown-chart-svg"
      role="img"
      aria-label="Bar chart"
    >
      {data.map((item, index) => {
        const barHeight = (item.count / maximum) * (height - paddingTop - paddingBottom)
        const x = index * slot + (slot - barWidth) / 2
        const y = height - paddingBottom - barHeight
        return (
          <g key={item.label}>
            <rect
              x={x}
              y={y}
              width={barWidth}
              height={barHeight}
              rx={3}
              fill={chartColors[index % chartColors.length]}
            >
              <title>{`${item.label}: ${item.count}`}</title>
            </rect>
            <text
              x={x + barWidth / 2}
              y={y - 4}
              textAnchor="middle"
              className="breakdown-chart-value"
            >
              {item.count}
            </text>
            <text
              x={x + barWidth / 2}
              y={height - 6}
              textAnchor="middle"
              className="breakdown-chart-label"
            >
              {truncatedLabel(item.label)}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

function ListChart({ data, total }: { data: DashboardBreakdown[]; total: number }) {
  return (
    <div className="breakdown-list">
      {data.map((item) => (
        <div className="dashboard-breakdown" key={item.label}>
          <div>
            <span>{item.label}</span>
            <strong>{item.count}</strong>
          </div>
          <div className="breakdown-list-progress">
            <span
              className="breakdown-list-fill"
              style={{ width: total ? `${Math.round((item.count / total) * 100)}%` : '0%' }}
            />
          </div>
        </div>
      ))}
    </div>
  )
}

export function BreakdownChart({ id, data, total }: BreakdownChartProps) {
  const [chartType, setChartType] = useState<ChartType>(() => {
    const stored = window.localStorage.getItem(`dashboard-chart-type:${id}`)
    return stored === 'pie' || stored === 'donut' || stored === 'bar' ? stored : 'list'
  })

  useEffect(() => {
    window.localStorage.setItem(`dashboard-chart-type:${id}`, chartType)
  }, [chartType, id])

  const slices = useMemo<Slice[]>(() => {
    return data.reduce<Slice[]>((accumulator, item, index) => {
      const startAngle = accumulator.length
        ? accumulator[accumulator.length - 1].endAngle
        : 0
      const sweep = total ? (item.count / total) * 360 : 0
      accumulator.push({
        label: item.label,
        count: item.count,
        startAngle,
        endAngle: startAngle + sweep,
        color: chartColors[index % chartColors.length],
      })
      return accumulator
    }, [])
  }, [data, total])

  if (!data.length) {
    return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No data" />
  }

  return (
    <div className="breakdown-chart">
      <Segmented
        size="small"
        block
        value={chartType}
        onChange={(value) => setChartType(value as ChartType)}
        options={chartTypeOptions}
      />
      {chartType === 'pie' && <PieChart slices={slices} donut={false} />}
      {chartType === 'donut' && <PieChart slices={slices} donut />}
      {chartType === 'bar' && <BarChart data={data} />}
      {chartType === 'list' && <ListChart data={data} total={total} />}
      <ChartLegend data={data} total={total} />
    </div>
  )
}
