import type { CompatibilityStatus, RiskLevel } from '../types/api'

export function riskLevelClasses(level: RiskLevel | string): string {
  switch (level) {
    case 'CRITICAL':
      return 'bg-red-100 text-red-900 ring-red-300'
    case 'HIGH':
      return 'bg-rose-50 text-rose-700 ring-rose-200'
    case 'MEDIUM':
      return 'bg-amber-50 text-amber-700 ring-amber-200'
    case 'LOW':
      return 'bg-emerald-50 text-emerald-700 ring-emerald-200'
    default:
      return 'bg-slate-100 text-slate-700 ring-slate-200'
  }
}

export function compatibilityClasses(status: CompatibilityStatus | string): string {
  switch (status) {
    case 'BREAKING':
      return 'bg-rose-50 text-rose-700 ring-rose-200'
    case 'NON_BREAKING':
      return 'bg-emerald-50 text-emerald-700 ring-emerald-200'
    case 'REVIEW_REQUIRED':
    case 'UNKNOWN':
      return 'bg-amber-50 text-amber-800 ring-amber-200'
    default:
      return 'bg-slate-100 text-slate-700 ring-slate-200'
  }
}

export function compatibilityLabel(status: CompatibilityStatus | string): string {
  switch (status) {
    case 'BREAKING':
      return 'Breaking'
    case 'NON_BREAKING':
      return 'Non-breaking'
    case 'REVIEW_REQUIRED':
    case 'UNKNOWN':
      return 'Review required'
    default:
      return status
  }
}

export function isReviewRequiredStatus(status: string): boolean {
  return status === 'REVIEW_REQUIRED' || status === 'UNKNOWN'
}

export function riskScoreColor(score: number): string {
  if (score >= 85) return '#b91c1c'
  if (score >= 60) return '#e11d48'
  if (score >= 30) return '#d97706'
  return '#059669'
}

export function riskLevelFromScore(score: number): RiskLevel {
  if (score >= 85) return 'CRITICAL'
  if (score >= 60) return 'HIGH'
  if (score >= 30) return 'MEDIUM'
  return 'LOW'
}
