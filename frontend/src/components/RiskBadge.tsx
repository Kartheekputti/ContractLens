import type { RiskLevel } from '../types/api'
import { riskLevelClasses } from '../utils/risk'
import { Badge } from './Badge'

interface RiskBadgeProps {
  level: RiskLevel | string
  score?: number
}

export function RiskBadge({ level, score }: RiskBadgeProps) {
  return (
    <Badge className={riskLevelClasses(level)}>
      {level}
      {typeof score === 'number' ? ` · ${score}` : ''}
    </Badge>
  )
}
