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
  assigned: { id: number; name: string }[]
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
}

export interface MyTime {
  open_entry: TimeEntry | null
  entries: TimeEntry[]
  hours_this_week: number
}

export interface TeamHours {
  user_id: number
  name: string
  hours: number
  clocked_in: boolean
}

export interface ChatMessage {
  id: number
  user_id: number
  user_name: string
  content: string
  created_at: string
}
