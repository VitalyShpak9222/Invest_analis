<template>
  <div class="landing-page">
    <!-- Header -->
    <header class="header">
      <div class="header-left">
        <h1 class="logo">ИнвестАнализ</h1>
      </div>
      <div class="header-right">
        <router-link to="/login" class="login-btn">Войти</router-link>
        <router-link to="/register" class="register-btn">Регистрация</router-link>
      </div>
    </header>

    <!-- Hero Section -->
    <section class="hero">
      <div class="hero-content">
        <h1>Простой и удобный учёт инвестиций</h1>
        <p class="hero-subtitle">Все инвестиции в одном месте</p>
        <div class="hero-features">
          <span>Календарь дивидендов</span>
          <span>Ребалансировка и помощь с покупками</span>
        </div>
        <div class="hero-cta">
          <router-link to="/register" class="cta-primary">Начать бесплатно</router-link>
        </div>
        <p class="trial-note">Две недели бесплатного доступа ко всему функционалу</p>
      </div>
    </section>

    <!-- Features Section -->
    <section class="features">
      <h2>Поддерживаем тысячи активов со всего мира</h2>
      <div class="features-grid">
        <div class="feature-card">
          <div class="feature-icon">📈</div>
          <h3>Акции</h3>
          <p>Российские и зарубежные акции с актуальными ценами</p>
        </div>
        <div class="feature-card">
          <div class="feature-icon">💵</div>
          <h3>Облигации</h3>
          <p>ОФЗ, корпоративные и муниципальные облигации</p>
        </div>
        <div class="feature-card">
          <div class="feature-icon">📊</div>
          <h3>Фонды ETF</h3>
          <p>Биржевые фонды для диверсификации портфеля</p>
        </div>
        <div class="feature-card">
          <div class="feature-icon">💱</div>
          <h3>Валюты</h3>
          <p>Валютные пары и криптовалюты</p>
        </div>
      </div>
    </section>

    <!-- Why Needed Section -->
    <section class="why-needed">
      <h2>Самые важные показатели всегда под рукой</h2>
      <p class="section-desc">
        Много времени уходит на Excel таблицы? Следить за инвестициями сложно? 
        Приложение брокера не показывает нужную информацию? Мы здесь чтобы помочь!
      </p>
      <div class="why-grid">
        <div class="why-card">
          <h3>Покажем вашу настоящую доходность</h3>
          <p>Какая часть вашей прибыли ушла на комиссии? Как правильно посчитать среднегодовую доходность? Как отличается прибыль в рублях от прибыли в долларах? У нас есть ответы!</p>
        </div>
        <div class="why-card">
          <h3>Сохраним время и деньги</h3>
          <p>Всего 5 минут чтобы добавить активы — остальное сделаем мы. Принимать правильные инвестиционные решения стало проще.</p>
        </div>
        <div class="why-card">
          <h3>Посчитаем выплаты дивидендов</h3>
          <p>Смотрите будущие выплаты дивидендов и купонов на год вперёд, а также следите за датами и суммами.</p>
        </div>
        <div class="why-card">
          <h3>Подробная аналитика</h3>
          <p>Отслеживайте дивидендные и купонные выплаты, следите за ростом выплат компаний и прогнозируйте свой пассивный доход.</p>
        </div>
      </div>
    </section>

    <!-- Calendar Section -->
    <section class="calendar-section">
      <h2>Календарь выплат</h2>
      <p>Календарь дивидендов помогает отследить даты поступления средств на счёт, сравнить с планируемыми выплатами и спрогнозировать доход на год вперёд</p>
      <div class="calendar-preview">
        <div class="month-nav">
          <button>&lt; Январь 2026 &gt;</button>
        </div>
        <div class="calendar-grid">
          <div class="payment-item">
            <span class="date">15 янв</span>
            <span class="ticker">SBER</span>
            <span class="amount">+25.50 ₽</span>
          </div>
          <div class="payment-item">
            <span class="date">20 янв</span>
            <span class="ticker">GAZP</span>
            <span class="amount">+8.72 ₽</span>
          </div>
          <div class="payment-item">
            <span class="date">28 янв</span>
            <span class="ticker">LKOH</span>
            <span class="amount">+315.00 ₽</span>
          </div>
        </div>
      </div>
    </section>

    <!-- Rebalancing Section -->
    <section class="rebalancing">
      <h2>Быстрая балансировка портфеля</h2>
      <p>Наши категории помогают иметь сбалансированный портфель, совершать ежемесячные покупки, вести несколько стратегий в одном портфеле</p>
      <div class="rebalance-preview">
        <div class="target-allocation">
          <h4>Целевое распределение</h4>
          <div class="allocation-bars">
            <div class="bar-item">
              <span class="label">Акции</span>
              <div class="bar"><div class="fill" style="width: 60%; background: #4f46e5;"></div></div>
              <span class="value">60%</span>
            </div>
            <div class="bar-item">
              <span class="label">Облигации</span>
              <div class="bar"><div class="fill" style="width: 25%; background: #0891b2;"></div></div>
              <span class="value">25%</span>
            </div>
            <div class="bar-item">
              <span class="label">ETF</span>
              <div class="bar"><div class="fill" style="width: 10%; background: #7c3aed;"></div></div>
              <span class="value">10%</span>
            </div>
            <div class="bar-item">
              <span class="label">Валюты</span>
              <div class="bar"><div class="fill" style="width: 5%; background: #64748b;"></div></div>
              <span class="value">5%</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Analytics Section -->
    <section class="analytics-section">
      <h2>Следите за эффективностью ваших инвестиций</h2>
      <div class="analytics-grid">
        <div class="analytics-card">
          <h3>Сравнение с индексами</h3>
          <p>Сравнивайте доходность ваших инвестиций с популярными индексами: S&P 500, MOEX, NASDAQ и другими</p>
        </div>
        <div class="analytics-card">
          <h3>Доходность с учётом риска</h3>
          <p>Мы считаем коэффициент Шарпа. Он помогает сбалансировать риск и доходность в портфеле</p>
        </div>
        <div class="analytics-card">
          <h3>Настоящая диверсификация</h3>
          <p>Мы показываем диверсификацию по секторам, странам, регионам и классам активов</p>
        </div>
      </div>
    </section>

    <!-- Testimonials -->
    <section class="testimonials">
      <h2>Присоединяйтесь к тысячам инвесторов</h2>
      <p class="section-desc">Посмотрите что говорят наши пользователи</p>
      <div class="testimonials-grid">
        <div class="testimonial-card">
          <p>"Отличный сервис! Крутая реализация раздела рекомендации. Теперь ребалансировка — это не поход в гугл таблицы, а автоматическое распределение по долям в красивом дизайне. Молодцы!"</p>
          <div class="author">
            <span class="name">Эмиль</span>
            <span class="role">Инвестор</span>
          </div>
        </div>
        <div class="testimonial-card">
          <p>"Сервисом доволен! Люблю добавлять сделки вручную. В целом, нравится следить за статистикой и движением своих активов. Успехов и процветания!"</p>
          <div class="author">
            <span class="name">Егор Карасёв</span>
            <span class="role">Инвестор-любитель</span>
          </div>
        </div>
        <div class="testimonial-card">
          <p>"Спасибо за отличный сервис! Здесь есть всё для обогащения: сравнение с индексами, множество графиков, показывающих портфель с разных сторон!"</p>
          <div class="author">
            <span class="name">Андрей Копытов</span>
            <span class="role">Инженер-программист</span>
          </div>
        </div>
      </div>
    </section>

    <!-- CTA Section -->
    <section class="cta-section">
      <h2>Начните управлять своими инвестициями уже сегодня</h2>
      <p>Две недели бесплатного доступа ко всему функционалу</p>
      <router-link to="/register" class="cta-button">Зарегистрироваться</router-link>
    </section>

    <!-- Footer -->
    <footer class="footer">
      <div class="footer-content">
        <div class="footer-brand">
          <h3>ИнвестАнализ</h3>
          <p>Ваш помощник в управлении инвестициями</p>
        </div>
        <div class="footer-links">
          <div class="link-group">
            <h4>Продукт</h4>
            <a href="#">Возможности</a>
            <a href="#">Тарифы</a>
            <a href="#">Безопасность</a>
          </div>
          <div class="link-group">
            <h4>Поддержка</h4>
            <a href="#">FAQ</a>
            <a href="#">Контакты</a>
          </div>
          <div class="link-group">
            <h4>Правовая информация</h4>
            <a href="#">Пользовательское соглашение</a>
            <a href="#">Политика конфиденциальности</a>
          </div>
        </div>
      </div>
      <div class="footer-bottom">
        <p>© 2026 ИнвестАнализ. Все права защищены.</p>
        <p class="disclaimer">
          Представленная информация не является индивидуальной инвестиционной рекомендацией.
        </p>
      </div>
    </footer>
  </div>
</template>

<script setup>
</script>

<style scoped>
.landing-page {
  min-height: 100vh;
  background: linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%);
}

/* Header */
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 40px;
  background: white;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  position: sticky;
  top: 0;
  z-index: 100;
}

.logo {
  font-size: 24px;
  font-weight: 700;
  color: #1a1a2e;
}

.header-right {
  display: flex;
  gap: 12px;
}

.login-btn, .register-btn {
  padding: 10px 20px;
  border-radius: 8px;
  font-weight: 500;
  text-decoration: none;
  transition: all 0.2s;
}

.login-btn {
  color: #4f46e5;
  background: transparent;
}

.login-btn:hover {
  background: #f5f3ff;
}

.register-btn {
  background: #4f46e5;
  color: white;
}

.register-btn:hover {
  background: #4338ca;
}

/* Hero */
.hero {
  padding: 80px 40px;
  text-align: center;
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
}

.hero h1 {
  font-size: 48px;
  font-weight: 700;
  color: #1a1a2e;
  margin-bottom: 16px;
  line-height: 1.2;
}

.hero-subtitle {
  font-size: 24px;
  color: #6b7280;
  margin-bottom: 24px;
}

.hero-features {
  display: flex;
  justify-content: center;
  gap: 24px;
  margin-bottom: 40px;
  flex-wrap: wrap;
}

.hero-features span {
  padding: 10px 20px;
  background: #f0f9ff;
  color: #0891b2;
  border-radius: 20px;
  font-weight: 500;
}

.hero-cta {
  margin-bottom: 16px;
}

.cta-primary {
  display: inline-block;
  padding: 16px 40px;
  background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
  color: white;
  font-size: 18px;
  font-weight: 600;
  border-radius: 12px;
  text-decoration: none;
  transition: transform 0.2s, box-shadow 0.2s;
}

.cta-primary:hover {
  transform: translateY(-2px);
  box-shadow: 0 10px 30px rgba(79, 70, 229, 0.3);
}

.trial-note {
  color: #9ca3af;
  font-size: 14px;
}

/* Features */
.features {
  padding: 60px 40px;
  background: white;
}

.features h2 {
  text-align: center;
  font-size: 28px;
  color: #1a1a2e;
  margin-bottom: 40px;
}

.features-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 24px;
  max-width: 1200px;
  margin: 0 auto;
}

.feature-card {
  padding: 30px;
  background: #f8fafc;
  border-radius: 16px;
  text-align: center;
  transition: transform 0.2s;
}

.feature-card:hover {
  transform: translateY(-4px);
}

.feature-icon {
  font-size: 48px;
  margin-bottom: 16px;
}

.feature-card h3 {
  font-size: 20px;
  color: #1a1a2e;
  margin-bottom: 8px;
}

.feature-card p {
  color: #6b7280;
  font-size: 14px;
}

/* Why Needed */
.why-needed {
  padding: 80px 40px;
  background: #f8fafc;
}

.why-needed h2 {
  text-align: center;
  font-size: 32px;
  color: #1a1a2e;
  margin-bottom: 16px;
}

.section-desc {
  text-align: center;
  color: #6b7280;
  font-size: 18px;
  max-width: 700px;
  margin: 0 auto 40px;
}

.why-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 24px;
  max-width: 1200px;
  margin: 0 auto;
}

.why-card {
  padding: 30px;
  background: white;
  border-radius: 16px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.why-card h3 {
  font-size: 18px;
  color: #1a1a2e;
  margin-bottom: 12px;
}

.why-card p {
  color: #6b7280;
  line-height: 1.6;
}

/* Calendar Section */
.calendar-section {
  padding: 80px 40px;
  background: white;
}

.calendar-section h2 {
  text-align: center;
  font-size: 32px;
  color: #1a1a2e;
  margin-bottom: 16px;
}

.calendar-section > p {
  text-align: center;
  color: #6b7280;
  max-width: 600px;
  margin: 0 auto 40px;
}

.calendar-preview {
  max-width: 600px;
  margin: 0 auto;
  background: #f8fafc;
  border-radius: 16px;
  padding: 24px;
}

.month-nav {
  text-align: center;
  margin-bottom: 20px;
}

.month-nav button {
  padding: 8px 20px;
  background: white;
  border: 1px solid #e8e8f0;
  border-radius: 8px;
  font-weight: 500;
  cursor: pointer;
}

.calendar-grid {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.payment-item {
  display: flex;
  align-items: center;
  padding: 16px;
  background: white;
  border-radius: 10px;
  gap: 20px;
}

.payment-item .date {
  min-width: 80px;
  color: #6b7280;
}

.payment-item .ticker {
  flex: 1;
  font-weight: 600;
  color: #1a1a2e;
}

.payment-item .amount {
  font-weight: 600;
  color: #16a34a;
}

/* Rebalancing */
.rebalancing {
  padding: 80px 40px;
  background: #f8fafc;
}

.rebalancing h2 {
  text-align: center;
  font-size: 32px;
  color: #1a1a2e;
  margin-bottom: 16px;
}

.rebalancing > p {
  text-align: center;
  color: #6b7280;
  max-width: 600px;
  margin: 0 auto 40px;
}

.rebalance-preview {
  max-width: 500px;
  margin: 0 auto;
  background: white;
  border-radius: 16px;
  padding: 30px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.target-allocation h4 {
  font-size: 16px;
  color: #1a1a2e;
  margin-bottom: 20px;
}

.allocation-bars {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.bar-item {
  display: flex;
  align-items: center;
  gap: 12px;
}

.bar-item .label {
  min-width: 100px;
  font-size: 14px;
  color: #6b7280;
}

.bar {
  flex: 1;
  height: 24px;
  background: #f3f4f6;
  border-radius: 12px;
  overflow: hidden;
}

.bar .fill {
  height: 100%;
  border-radius: 12px;
}

.bar-item .value {
  min-width: 50px;
  text-align: right;
  font-weight: 600;
  color: #1a1a2e;
}

/* Analytics */
.analytics-section {
  padding: 80px 40px;
  background: white;
}

.analytics-section h2 {
  text-align: center;
  font-size: 32px;
  color: #1a1a2e;
  margin-bottom: 40px;
}

.analytics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 24px;
  max-width: 1200px;
  margin: 0 auto;
}

.analytics-card {
  padding: 30px;
  background: #f8fafc;
  border-radius: 16px;
}

.analytics-card h3 {
  font-size: 18px;
  color: #1a1a2e;
  margin-bottom: 12px;
}

.analytics-card p {
  color: #6b7280;
  line-height: 1.6;
}

/* Testimonials */
.testimonials {
  padding: 80px 40px;
  background: #f8fafc;
}

.testimonials h2 {
  text-align: center;
  font-size: 32px;
  color: #1a1a2e;
  margin-bottom: 8px;
}

.testimonials-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 24px;
  max-width: 1200px;
  margin: 40px auto 0;
}

.testimonial-card {
  padding: 30px;
  background: white;
  border-radius: 16px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.testimonial-card p {
  color: #4a4a68;
  line-height: 1.7;
  margin-bottom: 20px;
}

.author {
  display: flex;
  flex-direction: column;
}

.author .name {
  font-weight: 600;
  color: #1a1a2e;
}

.author .role {
  font-size: 14px;
  color: #9ca3af;
}

/* CTA Section */
.cta-section {
  padding: 80px 40px;
  background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
  text-align: center;
  color: white;
}

.cta-section h2 {
  font-size: 32px;
  margin-bottom: 16px;
}

.cta-section p {
  font-size: 18px;
  opacity: 0.9;
  margin-bottom: 32px;
}

.cta-button {
  display: inline-block;
  padding: 16px 40px;
  background: white;
  color: #4f46e5;
  font-size: 18px;
  font-weight: 600;
  border-radius: 12px;
  text-decoration: none;
  transition: transform 0.2s;
}

.cta-button:hover {
  transform: translateY(-2px);
}

/* Footer */
.footer {
  background: #1a1a2e;
  color: white;
  padding: 60px 40px 30px;
}

.footer-content {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 40px;
  max-width: 1200px;
  margin: 0 auto 40px;
}

.footer-brand h3 {
  font-size: 24px;
  margin-bottom: 8px;
}

.footer-brand p {
  color: #9ca3af;
}

.footer-links {
  display: flex;
  gap: 60px;
  flex-wrap: wrap;
}

.link-group h4 {
  font-size: 14px;
  text-transform: uppercase;
  color: #9ca3af;
  margin-bottom: 16px;
}

.link-group a {
  display: block;
  color: #d1d5db;
  text-decoration: none;
  margin-bottom: 8px;
  font-size: 14px;
}

.link-group a:hover {
  color: white;
}

.footer-bottom {
  text-align: center;
  padding-top: 30px;
  border-top: 1px solid #374151;
}

.footer-bottom p {
  color: #9ca3af;
  font-size: 14px;
}

.footer-bottom .disclaimer {
  margin-top: 8px;
  font-size: 12px;
  opacity: 0.7;
}

/* Responsive */
@media (max-width: 768px) {
  .hero h1 {
    font-size: 32px;
  }
  
  .hero-subtitle {
    font-size: 18px;
  }
  
  .header {
    padding: 16px 20px;
  }
  
  .hero, .features, .why-needed, .calendar-section, .rebalancing, .analytics-section, .testimonials, .cta-section {
    padding: 60px 20px;
  }
  
  .footer-links {
    gap: 30px;
  }
}
</style>
