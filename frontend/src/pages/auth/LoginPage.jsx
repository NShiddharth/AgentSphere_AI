import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import AuthShowcase from '../../components/auth/AuthShowcase'
import Alert from '../../components/common/Alert'
import BrandLogo from '../../components/common/BrandLogo'
import Button from '../../components/common/Button'
import { ArrowRightIcon, EyeIcon, EyeOffIcon } from '../../components/common/Icons'
import { useAuth } from '../../context/AuthContext'
import { extractApiError } from '../../utils/errorUtils'
import '../../styles/auth.css'

function LoginPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const { login } = useAuth()

  const prefilledEmail = location.state?.email || ''
  const registeredBanner = Boolean(location.state?.registrationSuccess)

  const [email, setEmail] = useState(prefilledEmail)
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [showRegisteredBanner, setShowRegisteredBanner] = useState(registeredBanner)

  const validate = () => {
    const errors = {}
    const trimmedEmail = email.trim()

    if (!trimmedEmail) {
      errors.email = 'Email address is required.'
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      errors.email = 'Enter a valid email address.'
    }

    if (!password) {
      errors.password = 'Password is required.'
    }

    setFieldErrors(errors)
    return Object.keys(errors).length === 0
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setErrorMessage('')
    setShowRegisteredBanner(false)

    if (!validate()) {
      return
    }

    setSubmitting(true)
    try {
      await login({
        email: email.trim(),
        password,
      })

      const redirectTo = location.state?.from?.pathname || '/dashboard'
      navigate(redirectTo, { replace: true })
    } catch (error) {
      setErrorMessage(extractApiError(error, 'Invalid email or password.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="as-auth-page">
      <AuthShowcase />

      <main className="as-auth-panel">
        <div className="as-auth-card">
          <div className="as-auth-card__mobile-brand">
            <BrandLogo />
          </div>

          <div className="as-auth-card__header">
            <h2 className="as-auth-card__title">Sign in to AgentSphere AI</h2>
            <p className="as-auth-card__subtitle">
              Authenticate with your workspace credentials to continue.
            </p>
          </div>

          {showRegisteredBanner && (
            <Alert variant="success" onDismiss={() => setShowRegisteredBanner(false)}>
              Account created successfully. Sign in with your new credentials.
            </Alert>
          )}

          {errorMessage && (
            <Alert variant="error" onDismiss={() => setErrorMessage('')}>
              {errorMessage}
            </Alert>
          )}

          <form className="as-auth-form" onSubmit={handleSubmit} noValidate>
            <div className="as-field">
              <label htmlFor="login-email" className="as-field__label">
                Email Address
              </label>
              <input
                id="login-email"
                name="email"
                type="email"
                autoComplete="email"
                className={`as-input ${fieldErrors.email ? 'as-input--error' : ''}`}
                placeholder="you@organization.com"
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value)
                  if (fieldErrors.email) {
                    setFieldErrors((prev) => ({ ...prev, email: '' }))
                  }
                }}
                disabled={submitting}
              />
              {fieldErrors.email && (
                <span className="as-field__error">{fieldErrors.email}</span>
              )}
            </div>

            <div className="as-field">
              <label htmlFor="login-password" className="as-field__label">
                Password
              </label>
              <div className="as-input-wrap">
                <input
                  id="login-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  className={`as-input as-input--with-action ${
                    fieldErrors.password ? 'as-input--error' : ''
                  }`}
                  placeholder="Enter your password"
                  value={password}
                  onChange={(event) => {
                    setPassword(event.target.value)
                    if (fieldErrors.password) {
                      setFieldErrors((prev) => ({ ...prev, password: '' }))
                    }
                  }}
                  disabled={submitting}
                />
                <button
                  type="button"
                  className="as-input__action"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOffIcon size={17} /> : <EyeIcon size={17} />}
                </button>
              </div>
              {fieldErrors.password && (
                <span className="as-field__error">{fieldErrors.password}</span>
              )}
            </div>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              fullWidth
              loading={submitting}
            >
              <span>{submitting ? 'Signing in...' : 'Sign In'}</span>
              {!submitting && <ArrowRightIcon size={16} />}
            </Button>
          </form>

          <div className="as-auth-card__footer">
            New to AgentSphere AI?{' '}
            <Link to="/register">Create an account</Link>
          </div>
        </div>
      </main>
    </div>
  )
}

export default LoginPage
