import { useState } from 'react';
import './App.css';

const API_URL = "https://maislan--pixel-art-api-comfyuiapi-generate.modal.run";

export default function App() {
  const [prompt, setPrompt] = useState("");
  const [imageUrl, setImageUrl] = useState("");
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState("");

  const generateImage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt) return;

    setIsGenerating(true);
    setImageUrl("");
    setError("");

    try {
      const response = await fetch(API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        // This matches the strict GenerationRequest Pydantic model we built in Python!
        body: JSON.stringify({ prompt: prompt }),
      });

      if (!response.ok) {
        throw new Error("Failed to generate image. The GPU might be warming up!");
      }

      const data = await response.json();
      setImageUrl(data.image_data); // This is the Base64 string we sent from Python
    } catch (err: any) {
      console.error(err);
      setError(err.message);
    } finally {
      setIsGenerating(false);
    }
  };

  return (
    <div className="app-container">
      <header>
        <h1>👾 Pixel Forge AI</h1>
        <p>Powered by Serverless ComfyUI & SDXL</p>
      </header>

      <main>
        <form onSubmit={generateImage} className="generator-form">
          <input
            type="text"
            placeholder="A brave knight holding a glowing sword..."
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            disabled={isGenerating}
            required
          />
          <button type="submit" disabled={isGenerating || !prompt}>
            {isGenerating ? "Initializing GPU & Rendering..." : "Generate Sprite"}
          </button>
        </form>

        {error && <div className="error-message">{error}</div>}

        <div className="image-display">
          {isGenerating && (
            <div className="loading-state">
              <div className="spinner"></div>
              <p>Waking up the cloud GPU. This takes about 25 seconds...</p>
            </div>
          )}
          
          {imageUrl && !isGenerating && (
            <div className="result-container">
              <img src={imageUrl} alt={prompt} />
              <a href={imageUrl} download="pixel-sprite.png" className="download-btn">
                Download Asset
              </a>
            </div>
          )}

          {!imageUrl && !isGenerating && !error && (
            <div className="empty-state">
              <p>Your 16-bit creation will appear here.</p>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}