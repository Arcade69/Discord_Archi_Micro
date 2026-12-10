import { Routes, Route} from "react-router-dom"

//Routes
import PublicRoute from './routes/PublicRoute'
import ProtectedRoute from './routes/ProtectedRoutes'

//Layout
import AppLayout from './components/AppLayout'

//Public pages
import NotFoundPage from './pages/NotFound'

//Auth Pages
import Login from './pages/auth/Login'
import Register from './pages/auth/Register'

//Protected Pages
import Home from './pages/Home'
import ServerPage from './pages/ServerPage'
import JoinServer from './pages/JoinServer'


function App() {

  return (
    <Routes>
      <Route element={<PublicRoute />}>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Home />} />
          <Route path="/join" element={<JoinServer />} />
          <Route path="/join/:code" element={<JoinServer />} />
          <Route path="/servers/:serverId" element={<ServerPage />} />
          <Route path="/servers/:serverId/channels/:channelId" element={<ServerPage />} />
        </Route>
      </Route>

      <Route path="*" element={<NotFoundPage />} />

    </Routes>
    
  )
}

export default App
