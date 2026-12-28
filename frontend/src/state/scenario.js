import { createContext, useContext } from 'react'

export const ScenarioContext = createContext(null)
export const useScenario = () => useContext(ScenarioContext)
