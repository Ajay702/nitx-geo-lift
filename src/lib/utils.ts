import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export const int = (x: number) => Math.round(x).toLocaleString('en-US')
export const pct = (x: number, d = 1) => `${(x * 100).toFixed(d)}%`
export const spct = (x: number, d = 1) => `${x >= 0 ? '+' : '−'}${Math.abs(x * 100).toFixed(d)}%`
