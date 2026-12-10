// Registers every page once. Later Units append their own entries here (add-only).
import ApprovalsPage from '../pages/ApprovalsPage'
import AuditPage from '../pages/AuditPage'
import CasePage from '../pages/CasePage'
import CasesPage from '../pages/CasesPage'
import LoginPage from '../pages/LoginPage'
import SignupPage from '../pages/SignupPage'
import VerifyPage from '../pages/VerifyPage'
import { registerRoute, routeRegistry } from './registry'

if (routeRegistry.length === 0) {
  registerRoute({ path: '/signup', label: 'Sign up', protected: false, component: SignupPage })
  registerRoute({ path: '/verify', label: 'Verify', protected: false, component: VerifyPage })
  registerRoute({ path: '/login', label: 'Sign in', protected: false, component: LoginPage })
  registerRoute({
    path: '/cases',
    label: 'Cases',
    nav: true,
    protected: true,
    component: CasesPage,
  })
  registerRoute({
    path: '/cases/:caseId',
    label: 'Case',
    protected: true,
    component: CasePage,
  })
  registerRoute({
    path: '/approvals',
    label: 'Approvals',
    nav: true,
    protected: true,
    component: ApprovalsPage,
  })
  registerRoute({
    path: '/audit-log',
    label: 'Audit',
    nav: true,
    protected: true,
    component: AuditPage,
  })
}
