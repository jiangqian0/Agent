import React from 'react';
import './App.css';

function App() {
  return (
    <div className="App">
      <header className="App-header">
        <h1>🐶 狗狗日记</h1>
        <p>分享我家毛孩子的日常点滴</p>
      </header>
      <main>
        <div className="diary-entry">
          <h2>今天的快乐时光</h2>
          <p>今天带狗狗去公园散步，它追着松鼠跑了好几圈，累得回家就睡着了！</p>
          <div className="photo-placeholder">[照片位置]</div>
        </div>
      </main>
    </div>
  );
}

export default App;