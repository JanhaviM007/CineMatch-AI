export default function Section({ title, subtitle, children }) {
  return (
    <section className="section-block">
      <div className="section-head">
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
      </div>
      {children}
    </section>
  )
}
