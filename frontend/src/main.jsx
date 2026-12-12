import { createRoot } from "react-dom/client";
import "./styles.css";
import App from "./App.jsx";

const boot = JSON.parse(document.getElementById("boot").textContent);
createRoot(document.getElementById("root")).render(<App boot={boot} />);
