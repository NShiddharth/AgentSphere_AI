import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import AuthShowcase from '../../components/auth/AuthShowcase'
import Alert from '../../components/common/Alert'
import BrandLogo from '../../components/common/BrandLogo'
import Button from '../../components/common/Button'
import { ArrowRightIcon, EyeIcon, EyeOffIcon } from '../../components/common/Icons'
import { useAuth } from '../../context/AuthContext'
import { extractApiError } from '../../utils/errorUtils'
import { getUtf8ByteLength } from '../../utils/formatters'
import '../../styles/auth.css'

function RegisterPage() {
  const navigate = useNavigate()
  const { register } = useAuth()

  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirmPassword, setShowConfirmPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})

  const validate = () => {
    const errors = {}
    const trimmedName = fullName.trim()
    const trimmedEmail = email.trim()

    if (!trimmedName) {
      errors.fullName = 'Full name is required.'
    } else if (trimmedName.length > 100) {
      errors.fullName = 'Full name cannot exceed 100 characters.'
    }

    if (!trimmedEmail) {
      errors.email = 'Email address is required.'
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      errors.email = 'Enter a valid email address.'
    } else if (trimmedEmail.length > 150) {
      errors.email = 'Email cannot exceed 150 characters.'
    }

    if (!password) {
      errors.password = 'Password is required.'
    } else if (password.length < 8) {
      errors.password = 'Password must contain at least 8 characters.'
    } else if (getUtf8ByteLength(password) > 72) {
      errors.password = 'Password cannot exceed 72 UTF-8 bytes.'
    }

    if (!confirmPassword) {
      errors.confirmPassword = 'Please confirm your password.'
    } else if (password !== confirmPassword) {
      errors.confirmPassword = 'Passwords do not match.'
    }

    setFieldErrors(errors)
    return Object.keys(errors).length === 0
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setErrorMessage('')

    if (!validate()) {
      return
    }

    setSubmitting(true)
    try {
      const registeredUser = await register({
        fullName: fullName.trim(),
        email: email.trim(),
        password,
      })

      navigate('/login', {
        replace: true,
        state: {
          registrationSuccess: true,
          email: registeredUser?.email || email.trim().toLowerCase(),
        },
      })
    } catch (error) {
      setErrorMessage(
        extractApiError(error, 'Unable to register account. Please review your inputs.'),
      )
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
            <h2 className="as-auth-card__title">Create your account</h2>
            <p className="as-auth-card__subtitle">
              Set up your AgentSphere AI workspace identity.
            </p>
          </div>

          {errorMessage && (
            <Alert variant="error" onDismiss={() => setErrorMessage('')}>
              {errorMessage}
            </Alert>
          )}

          <form className="as-auth-form" onSubmit={handleSubmit} noValidate>
            <div className="as-field">
              <label htmlFor="register-fullname" className="as-field__label">
                Full Name
              </label>
              <input
                id="register-fullname"
                name="fullName"
                type="text"
                autoComplete="name"
                maxLength={100}
                className={`as-input ${fieldErrors.fullName ? 'as-input--error' : ''}`}
                placeholder="Ada Lovelace"
                value={fullName}
                onChange={(event) => {
                  setFullName(event.target.value)
                  if (fieldErrors.fullName) {
                    setFieldErrors((prev) => ({ ...prev, fullName: '' }))
                  }
                }}
                disabled={submitting}
              />
              {fieldErrors.fullName && (
                <span className="as-field__error">{fieldErrors.fullName}</span>
              )}
            </div>

            <div className="as-field">
              <label htmlFor="register-email" className="as-field__label">
                Email Address
              </label>
              <input
                id="register-email"
                name="email"
                type="email"
                autoComplete="email"
                maxLength={150}
                className={`as-input ${fieldErrors.email ? 'as-input--error' : ''}`}
                placeholder="ada@organization.com"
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
              <div className="as-field__label-row">
                <label htmlFor="register-password" className="as-field__label">
                  Password
                </label>
                <span className="as-field__hint">8–72 characters</span>
              </div>
              <div className="as-input-wrap">
                <input
                  id="register-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  className={`as-input as-input--with-action ${
                    fieldErrors.password ? 'as-input--error' : ''
                  }`}
                  placeholder="Create a strong password"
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

            <div className="as-field">
              <label htmlFor="register-confirm-password" className="as-field__label">
                Confirm Password
              </label>
              <div className="as-input-wrap">
                <input
                  id="register-confirm-password"
                  name="confirmPassword"
                  type={showConfirmPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  className={`as-input as-input--with-action ${
                    fieldErrors.confirmPassword ? 'as-input--error' : ''
                  }`}
                  placeholder="Re-enter your password"
                  value={confirmPassword}
                  onChange={(event) => {
                    setConfirmPassword(event.target.value)
                    if (fieldErrors.confirmPassword) {
                      setFieldErrors((prev) => ({ ...prev, confirmPassword: '' }))
                    }
                  }}
                  disabled={submitting}
                />
                <button
                  type="button"
                  className="as-input__action"
                  onClick={() => setShowConfirmPassword((prev) => !prev)}
                  aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
                >
                  {showConfirmPassword ? <EyeOffIcon size={17} /> : <EyeIcon size={17} />}
                </button>
              </div>
              {fieldErrors.confirmPassword && (
                <span className="as-field__error">{fieldErrors.confirmPassword}</span>
              )}
            </div>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              fullWidth
              loading={submitting}
            >
              <span>{submitting ? 'Creating account...' : 'Create Account'}</span>
              {!submitting && <ArrowRightIcon size={16} />}
            </Button>
          </form>

          <div className="as-auth-card__footer">
            Already have an account?{' '}
            <Link to="/login">Sign in</Link>
          </div>
        </div>
      </main>
    </div>
  )
}

export default RegisterPage
