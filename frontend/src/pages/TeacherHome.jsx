import { Link, useLocation } from 'react-router-dom'
import { Async, Avatar, Empty, Meter, PageHead, useApi } from '../ui.jsx'

export default function TeacherHome() {
  const q = useApi('/teacher/roster')
  const { state } = useLocation()
  return (
    <Async q={q}>
      {({ term, scholars }) => {
        const done = scholars.filter((r) => r.entry).length
        const pending = scholars.length - done
        return (
          <>
            <PageHead title="My scholars" sub={`${term.name} term`} />
            {state?.saved && (
              <div className="saved-banner" role="status">
                <p>Saved progress for {state.saved}.</p>
                {state.nextId
                  ? <Link className="btn btn-primary" to={`/teacher/entry/${state.nextId}`}>Next: {state.nextName}</Link>
                  : <p className="small">That was the last one. Every scholar is done for this term.</p>}
              </div>
            )}
            {scholars.length === 0 ? (
              <Empty>No scholars are assigned to you yet. The school office can assign them.</Empty>
            ) : (
              <>
                <Meter done={done} total={scholars.length} label="done this term" />
                {done === 0 && <p className="muted">No progress yet this term. Your scholars are listed below.</p>}
                <ul className="ledger roster">
                  {scholars.map(({ scholar: s, entry }) => (
                    <li key={s.id}>
                      <Link to={`/teacher/entry/${s.id}`} className="roster-row">
                        <Avatar name={`${s.first_name} ${s.last_name}`} />
                        <span className="roster-who">
                          <span className="sl-name">{s.first_name} {s.last_name}</span>
                          <span className="small muted">{s.class_name}, {s.fund_name}</span>
                        </span>
                        {entry
                          ? <span className="status status-done">Done, {entry.attendance_pct}%, {entry.grade_band}</span>
                          : <span className="status status-pending">To fill in</span>}
                      </Link>
                    </li>
                  ))}
                </ul>
                {pending > 0 && <p className="small muted">{pending} still to fill in. Tap a name to add progress.</p>}
              </>
            )}
          </>
        )
      }}
    </Async>
  )
}
