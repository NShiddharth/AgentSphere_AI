import BrandLogo from '../common/BrandLogo'
import { ActivityIcon, CpuIcon, ShieldIcon, SparklesIcon } from '../common/Icons'
import '../../styles/auth.css'

const HIGHLIGHTS = [
  {
    icon: <CpuIcon size={16} />,
    title: '6-Agent Orchestration',
    desc: 'Coordinator, Research, RAG, Analysis, Verification & Writer architecture.',
  },
  {
    icon: <SparklesIcon size={16} />,
    title: 'Grounded RAG Intelligence',
    desc: 'Context-aware retrieval backed by LangChain, LangGraph & vector indexing.',
  },
  {
    icon: <ShieldIcon size={16} />,
    title: 'Spring Security & JWT',
    desc: 'Stateless token authentication and isolated per-user conversation ownership.',
  },
  {
    icon: <ActivityIcon size={16} />,
    title: 'Modular Microservices',
    desc: 'React UI + Java 21 Spring Boot primary API + Python Flask AI service.',
  },
]

function AuthShowcase() {
  return (
    <aside className="as-auth-showcase" aria-label="AgentSphere AI overview">
      <BrandLogo />

      <div className="as-auth-showcase__content">
        <span className="as-auth-showcase__eyebrow">
          <SparklesIcon size={14} />
          Enterprise Multi-Agent RAG Platform
        </span>

        <h1 className="as-auth-showcase__title">
          Autonomous intelligence built on <span>verified context</span>.
        </h1>

        <p className="as-auth-showcase__desc">
          AgentSphere AI unifies Spring Boot security, structured MySQL persistence,
          and multi-agent LangGraph workflows into a single workspace for research,
          synthesis, and verification.
        </p>

        <div className="as-auth-features">
          {HIGHLIGHTS.map((item) => (
            <div key={item.title} className="as-auth-feature">
              <div className="as-auth-feature__title">
                {item.icon}
                <span>{item.title}</span>
              </div>
              <p className="as-auth-feature__desc">{item.desc}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="as-auth-showcase__footer">
        <span>Java 21 • Spring Boot</span>
        <span>•</span>
        <span>React + Vite</span>
        <span>•</span>
        <span>LangChain &amp; LangGraph</span>
      </div>
    </aside>
  )
}

export default AuthShowcase
