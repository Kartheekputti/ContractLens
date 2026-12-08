import {
  PolarAngleAxis,
  RadialBar,
  RadialBarChart,
  ResponsiveContainer,
} from 'recharts'
import { riskScoreColor } from '../../utils/risk'

interface RiskScoreChartProps {
  score: number
  level: string
}

export function RiskScoreChart({ score, level }: RiskScoreChartProps) {
  const data = [{ name: 'Risk', value: Math.max(0, Math.min(100, score)) }]
  const color = riskScoreColor(score)

  return (
    <div className="relative h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <RadialBarChart
          cx="50%"
          cy="50%"
          innerRadius="70%"
          outerRadius="100%"
          barSize={18}
          data={data}
          startAngle={90}
          endAngle={-270}
        >
          <PolarAngleAxis type="number" domain={[0, 100]} tick={false} />
          <RadialBar background dataKey="value" cornerRadius={10} fill={color} />
        </RadialBarChart>
      </ResponsiveContainer>
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
        <p className="text-3xl font-semibold text-slate-900">{score}</p>
        <p className="text-sm font-medium text-slate-500">{level}</p>
      </div>
    </div>
  )
}
