// Registers every page once. Later Units append their own entries here (add-only).
// A page behind sign-in is exported from `appPages.ts` and wrapped in `later` below.
import { lazy } from 'react'
import JoinPage from '../pages/JoinPage'
import LandingPage from '../pages/LandingPage'
import LoginPage from '../pages/LoginPage'
import ResetPage from '../pages/ResetPage'
import SignupPage from '../pages/SignupPage'
import VerifyPage from '../pages/VerifyPage'
import { registerRoute, routeRegistry } from './registry'

const later = (name: keyof typeof import('./appPages')) =>
  lazy(() => import('./appPages').then((pages) => ({ default: pages[name] })))

if (routeRegistry.length === 0) {
  registerRoute({ path: '/', label: 'Home', protected: false, component: LandingPage })
  registerRoute({
    path: '/signup',
    label: 'Sign up',
    bare: true,
    protected: false,
    component: SignupPage,
  })
  registerRoute({
    path: '/verify',
    label: 'Verify',
    bare: true,
    protected: false,
    component: VerifyPage,
  })
  registerRoute({ path: '/join', label: 'Join', bare: true, protected: false, component: JoinPage })
  registerRoute({
    path: '/reset',
    label: 'Reset password',
    bare: true,
    protected: false,
    component: ResetPage,
  })
  registerRoute({
    path: '/login',
    label: 'Sign in',
    bare: true,
    protected: false,
    component: LoginPage,
  })
  registerRoute({
    path: '/workspaces',
    label: 'Workspaces',
    bare: true,
    protected: true,
    component: later('WorkspacesPage'),
  })
  registerRoute({
    path: '/overview',
    label: 'Overview',
    nav: true,
    protected: true,
    component: later('OverviewPage'),
  })
  registerRoute({
    path: '/cases',
    label: 'Cases',
    nav: true,
    protected: true,
    component: later('CasesPage'),
  })
  registerRoute({
    path: '/cases/:caseId',
    label: 'Case',
    protected: true,
    component: later('CasePage'),
  })
  registerRoute({
    path: '/orders',
    label: 'Orders',
    nav: true,
    protected: true,
    component: later('OrdersPage'),
  })
  registerRoute({
    path: '/orders/:salesOrderId',
    label: 'Order',
    protected: true,
    component: later('OrderPage'),
  })
  registerRoute({
    path: '/stock',
    label: 'Stock',
    nav: true,
    protected: true,
    component: later('StockPage'),
  })
  registerRoute({
    path: '/approvals',
    label: 'Approvals',
    nav: true,
    protected: true,
    component: later('ApprovalsPage'),
  })
  registerRoute({
    path: '/payments',
    label: 'Payments',
    nav: true,
    protected: true,
    component: later('PaymentsPage'),
  })
  registerRoute({
    path: '/payments/:statementId',
    label: 'Statement',
    protected: true,
    component: later('PaymentStatementPage'),
  })
  registerRoute({
    path: '/procurement',
    label: 'Procurement',
    nav: true,
    protected: true,
    component: later('PurchasesPage'),
  })
  registerRoute({
    path: '/procurement/vendors/:vendorId',
    label: 'Supplier',
    protected: true,
    component: later('VendorPage'),
  })
  registerRoute({
    path: '/procurement/:purchaseId',
    label: 'Purchase',
    protected: true,
    component: later('PurchasePage'),
  })
  registerRoute({
    path: '/records',
    label: 'Records',
    nav: true,
    protected: true,
    component: later('RecordsPage'),
  })
  registerRoute({
    path: '/knowledge',
    label: 'Knowledge',
    nav: true,
    protected: true,
    component: later('KnowledgePage'),
  })
  registerRoute({
    path: '/team',
    label: 'Team',
    nav: true,
    protected: true,
    component: later('TeamPage'),
  })
  registerRoute({
    path: '/settings',
    label: 'Settings',
    nav: true,
    protected: true,
    component: later('SettingsPage'),
  })
  registerRoute({
    path: '/audit-log',
    label: 'Audit',
    nav: true,
    protected: true,
    component: later('AuditPage'),
  })
  registerRoute({
    path: '/connect/zoho',
    label: 'Connect Zoho Books',
    protected: true,
    component: later('ZohoReturnPage'),
  })
}
