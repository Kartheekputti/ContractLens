import {
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts'

interface CompatibilityChartProps {
  breaking: number
  nonBreaking: number
  reviewRequired: number
}

const COLORS = {
  Breaking: '#e11d48',
  'Non-breaking': '#059669',
  'Review required': '#d97706',
}

export function CompatibilityChart({
  breaking,
  nonBreaking,
  reviewRequired,
}: CompatibilityChartProps) {
  const data = [
    { name: 'Breaking', value: breaking },
    { name: 'Non-breaking', value: nonBreaking },
    { name: 'Review required', value: reviewRequired },
  ].filter((item) => item.value > 0)

  if (data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-slate-500">
        No changes to visualize.
      </div>
    )
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" innerRadius={55} outerRadius={90} paddingAngle={2}>
            {data.map((entry) => (
              <Cell key={entry.name} fill={COLORS[entry.name as keyof typeof COLORS]} />
            ))}
          </Pie>
          <Tooltip />
          <Legend />
        </PieChart>
      </ResponsiveContainer>
    </div>
  )
}
