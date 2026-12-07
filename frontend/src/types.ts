export type Role = 'manager' | 'employee'

export interface User {
  id: number
  name: string
  email: string
  role: Role
  max_hours_per_week: number
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: User
}

export interface Availability {
  id: number
  user_id: number
  weekday: number
  start_time: string
  end_time: string
}

export interface Shift {
  id: number
  title: string
  date: string
  start_time: string
  end_time: string
  required_staff: number
  assigned: Assigned[]
}

export interface Break {
  id: number
  kind: 'break' | 'lunch'
  start_time: string
  end_time: string
}

export interface Assigned {
  id: number
  name: string
  breaks: Break[]
}

export interface Candidate {
  user_id: number
  name: string
  eligible: boolean
  reason: string
  week_hours: number
  max_hours: number
}

export type TodayStatus = 'upcoming' | 'due' | 'late' | 'working' | 'on_break' | 'done' | 'missed' | 'unscheduled'

export interface TodayRow {
  user_id: number
  name: string
  shift_id: number | null
  shift_title: string | null
  start_time: string | null
  end_time: string | null
  breaks: Break[]
  status: TodayStatus
  clocked_in_at: string | null
  on_break_since: string | null
}

export interface TodayData {
  date: string
  now: string
  rows: TodayRow[]
  active_shifts: { shift_id: number; title: string; start_time: string; end_time: string; required: number; present: number }[]
}

export interface ScheduleProposal {
  week_start: string
  status: string
  assignments: { shift_id: number; user_id: number }[]
  unfilled: Record<string, number>
  hours_by_user: Record<string, number>
}

export interface TimeEntry {
  id: number
  user_id: number
  clock_in: string
  clock_out: string | null
  break_minutes: number
}

export interface MyTime {
  open_entry: TimeEntry | null
  on_break_since: string | null
  entries: TimeEntry[]
  hours_this_week: number
}

export interface TeamHours {
  user_id: number
  name: string
  hours: number
  clocked_in: boolean
  on_break: boolean
}

export interface ChatMessage {
  id: number
  user_id: number
  user_name: string
  content: string
  created_at: string
}
