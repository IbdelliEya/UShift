import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { api, chatSocketUrl, tokenStore } from '../api'
import { formatDateTime } from '../dates'
import type { ChatMessage, User } from '../types'

type Status = 'connecting' | 'online' | 'offline'

export default function ChatPage({ user }: { user: User }) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [text, setText] = useState('')
  const [status, setStatus] = useState<Status>('connecting')
  const [notice, setNotice] = useState('')
  const socket = useRef<WebSocket | null>(null)
  const bottom = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    let closed = false
    let retry: ReturnType<typeof setTimeout> | undefined

    api<ChatMessage[]>('/api/chat/messages').then(setMessages).catch(() => {})

    function connect() {
      setStatus('connecting')
      const ws = new WebSocket(chatSocketUrl())
      socket.current = ws
      ws.onopen = () => ws.send(JSON.stringify({ token: tokenStore.get() }))
      ws.onmessage = (event) => {
        const data = JSON.parse(event.data)
        if (data.type === 'ready') setStatus('online')
        if (data.type === 'message') setMessages((prev) => [...prev.slice(-199), data.message])
        if (data.type === 'error') setNotice(data.detail)
      }
      ws.onclose = () => {
        setStatus('offline')
        if (!closed) retry = setTimeout(connect, 3000)
      }
    }
    connect()

    return () => {
      closed = true
      clearTimeout(retry)
      socket.current?.close()
    }
  }, [])

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  function send(e: FormEvent) {
    e.preventDefault()
    const content = text.trim()
    if (!content || socket.current?.readyState !== WebSocket.OPEN) return
    socket.current.send(JSON.stringify({ content }))
    setText('')
    setNotice('')
  }

  return (
    <section className="card chat">
      <div className="chat-head">
        <h2>Team chat</h2>
        <span className={`dot ${status === 'online' ? 'on' : ''}`}>{status}</span>
      </div>
      <div className="messages" role="log" aria-live="polite" aria-label="Messages">
        {messages.length === 0 && <p className="muted center">No messages yet. Say hello to your team!</p>}
        {messages.map((m) => (
          <div key={m.id} className={m.user_id === user.id ? 'msg mine' : 'msg'}>
            <div className="msg-meta">
              {m.user_id === user.id ? 'You' : m.user_name} · {formatDateTime(m.created_at)}
            </div>
            <div className="msg-body">{m.content}</div>
          </div>
        ))}
        <div ref={bottom} />
      </div>
      {notice && <p className="error small">{notice}</p>}
      <form className="chat-input" onSubmit={send}>
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={status === 'online' ? 'Write a message…' : 'Connecting…'}
          aria-label="Message"
          maxLength={1000}
          disabled={status !== 'online'}
        />
        <button className="primary" disabled={status !== 'online' || !text.trim()}>
          Send
        </button>
      </form>
    </section>
  )
}
