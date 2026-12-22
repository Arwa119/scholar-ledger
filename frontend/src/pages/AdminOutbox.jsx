import { Async, Empty, PageHead, fmtDateTime, useApi } from '../ui.jsx'

export function OutboxList({ items, compact }) {
  return (
    <ul className="ledger outbox">
      {items.map((o) => (
        <li key={o.id} className="outbox-row">
          <div className="outbox-top">
            <p><strong>{o.fund_name}</strong>, {o.term_name}</p>
            <span className="demo-tag">Demo: not actually sent</span>
          </div>
          <p className="small muted">
            {o.channel === 'whatsapp' ? 'WhatsApp' : 'Email'} to {o.recipient}, {fmtDateTime(o.sent_at)}{o.sent_by_name ? ` by ${o.sent_by_name}` : ''}
          </p>
          {!compact && <p className="outbox-msg">{o.message}</p>}
        </li>
      ))}
    </ul>
  )
}

export default function AdminOutbox() {
  const q = useApi('/outbox')
  return (
    <>
      <PageHead
        title="Outbox"
        sub="Every report sent to a family. In this demo nothing leaves the computer: each send is only written down here."
      />
      <Async q={q}>
        {(items) => items.length === 0
          ? <Empty>Nothing has been sent yet. Send a report from Term reports and it will appear here.</Empty>
          : <OutboxList items={items} />}
      </Async>
    </>
  )
}
