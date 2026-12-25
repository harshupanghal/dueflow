// Registers every page once. Later Units append their own entries here (add-only).
import ApprovalsPage from '../pages/ApprovalsPage'
import AuditPage from '../pages/AuditPage'
import CasePage from '../pages/CasePage'
import CasesPage from '../pages/CasesPage'
import JoinPage from '../pages/JoinPage'
import KnowledgePage from '../pages/KnowledgePage'
import LandingPage from '../pages/LandingPage'
import LoginPage from '../pages/LoginPage'
import OrderPage from '../pages/OrderPage'
import OrdersPage from '../pages/OrdersPage'
import OverviewPage from '../pages/OverviewPage'
import PaymentStatementPage from '../pages/PaymentStatementPage'
import PaymentsPage from '../pages/PaymentsPage'
import PurchasePage from '../pages/PurchasePage'
import PurchasesPage from '../pages/PurchasesPage'
import RecordsPage from '../pages/RecordsPage'
import ResetPage from '../pages/ResetPage'
import SignupPage from '../pages/SignupPage'
import StockPage from '../pages/StockPage'
import TeamPage from '../pages/TeamPage'
import VendorPage from '../pages/VendorPage'
import VerifyPage from '../pages/VerifyPage'
import { registerRoute, routeRegistry } from './registry'

if (routeRegistry.length === 0) {
  registerRoute({ path: '/', label: 'Home', protected: false, component: LandingPage })
  registerRoute({ path: '/signup', label: 'Sign up', protected: false, component: SignupPage })
  registerRoute({ path: '/verify', label: 'Verify', protected: false, component: VerifyPage })
  registerRoute({ path: '/join', label: 'Join', protected: false, component: JoinPage })
  registerRoute({ path: '/reset', label: 'Reset password', protected: false, component: ResetPage })
  registerRoute({ path: '/login', label: 'Sign in', protected: false, component: LoginPage })
  registerRoute({
    path: '/overview',
    label: 'Overview',
    nav: true,
    protected: true,
    component: OverviewPage,
  })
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
    path: '/orders',
    label: 'Orders',
    nav: true,
    protected: true,
    component: OrdersPage,
  })
  registerRoute({
    path: '/orders/:salesOrderId',
    label: 'Order',
    protected: true,
    component: OrderPage,
  })
  registerRoute({
    path: '/stock',
    label: 'Stock',
    nav: true,
    protected: true,
    component: StockPage,
  })
  registerRoute({
    path: '/approvals',
    label: 'Approvals',
    nav: true,
    protected: true,
    component: ApprovalsPage,
  })
  registerRoute({
    path: '/payments',
    label: 'Payments',
    nav: true,
    protected: true,
    component: PaymentsPage,
  })
  registerRoute({
    path: '/payments/:statementId',
    label: 'Statement',
    protected: true,
    component: PaymentStatementPage,
  })
  registerRoute({
    path: '/procurement',
    label: 'Procurement',
    nav: true,
    protected: true,
    component: PurchasesPage,
  })
  registerRoute({
    path: '/procurement/vendors/:vendorId',
    label: 'Supplier',
    protected: true,
    component: VendorPage,
  })
  registerRoute({
    path: '/procurement/:purchaseId',
    label: 'Purchase',
    protected: true,
    component: PurchasePage,
  })
  registerRoute({
    path: '/records',
    label: 'Records',
    nav: true,
    protected: true,
    component: RecordsPage,
  })
  registerRoute({
    path: '/knowledge',
    label: 'Knowledge',
    nav: true,
    protected: true,
    component: KnowledgePage,
  })
  registerRoute({ path: '/team', label: 'Team', nav: true, protected: true, component: TeamPage })
  registerRoute({
    path: '/audit-log',
    label: 'Audit',
    nav: true,
    protected: true,
    component: AuditPage,
  })
}
