import { useParams, Link } from 'react-router-dom'
import { Async, DemoStrip, useApi } from '../ui.jsx'
import ReportView from './ReportView.jsx'

export default function Share() {
  const { token } = useParams()
  const q = useApi(`/share/${encodeURIComponent(token)}`)
  return (
    <>
      <DemoStrip />
      <main className="public-wrap" id="main">
        {q.error?.status === 404 ? (
          <div className="center-page">
            <h1>This link does not open a report</h1>
            <p>It may have been copied only in part. Ask the school office to send it again.</p>
            <p><Link to="/">See the scholarship page</Link></p>
          </div>
        ) : (
          <Async q={q}>
            {(data) => (
              <>
                <p className="trust-line">{data.trust_name}</p>
                <ReportView
                  data={data}
                  actions={<a className="btn btn-primary" href={`/api/share/${encodeURIComponent(token)}/pdf`} download>Download PDF</a>}
                />
                <p className="muted small foot-note">This is a private link for the family. Please do not post it publicly.</p>
              </>
            )}
          </Async>
        )}
      </main>
    </>
  )
}
