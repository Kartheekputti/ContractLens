import type { CompatibilityStatus } from '../types/api'
import { compatibilityClasses, compatibilityLabel } from '../utils/risk'
import { Badge } from './Badge'

interface CompatibilityBadgeProps {
  status: CompatibilityStatus | string
}

export function CompatibilityBadge({ status }: CompatibilityBadgeProps) {
  return <Badge className={compatibilityClasses(status)}>{compatibilityLabel(status)}</Badge>
}
