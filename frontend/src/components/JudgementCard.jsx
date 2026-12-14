import styles from './JudgementCard.module.css'

const LEVEL_LABEL = {
  confirmed: '확정',
  caution: '주의',
  unknown: '정보 없음',
}

// 내 정보와 관련된 근거는 따로 모아서 강조
const MY_INFO_TYPES = ['pregnancy', 'age', 'elderly', 'condition_text']

// 판정 카드: 서버가 준 판정 결과를 그대로 그림
function JudgementCard({ judgement }) {
  const { level, title, drugs, findings, notices, data_as_of } = judgement
  const myInfo = findings.filter((f) => MY_INFO_TYPES.includes(f.type))
  const others = findings.filter((f) => !MY_INFO_TYPES.includes(f.type))

  return (
    <div className={`${styles.card} ${styles[level]}`}>
      <div className={styles.head}>
        <span className={styles.level}>{LEVEL_LABEL[level]}</span>
        <strong>{title}</strong>
      </div>

      {drugs.length > 0 && (
        <div className={styles.drugs}>{drugs.map((d) => d.item_name).join(' + ')}</div>
      )}

      {others.length > 0 && (
        <ul className={styles.findings}>
          {others.map((f, i) => (
            <li key={i}>
              {f.detail}
              <span className={styles.source}>{f.source}</span>
            </li>
          ))}
        </ul>
      )}

      {myInfo.length > 0 && (
        <div className={styles.myInfo}>
          <div className={styles.subTitle}>내 정보 관련 주의</div>
          <ul className={styles.findings}>
            {myInfo.map((f, i) => (
              <li key={i}>
                {f.detail}
                {f.quote && <q className={styles.quote}>{f.quote}</q>}
              </li>
            ))}
          </ul>
        </div>
      )}

      {notices.length > 0 && (
        <ul className={styles.notices}>
          {notices.map((n, i) => (
            <li key={i}>{n}</li>
          ))}
        </ul>
      )}

      <div className={styles.asOf}>데이터 기준일 {data_as_of}</div>
    </div>
  )
}

export default JudgementCard
