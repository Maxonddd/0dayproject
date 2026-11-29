import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip,
  Legend,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid
} from 'recharts'

import {
  ChartPie,
  TrendingUp
} from 'lucide-react'


interface SecurityEvent {
  timestamp: string
  risk_score?: number | null
  risk_level?: 'LOW' | 'MEDIUM' | 'HIGH' | null
}


interface Props {
  events: SecurityEvent[]
}


export default function SecurityAnalytics({ events }: Props) {

  const riskDistribution = [
    {
      name: 'Low',
      value: events.filter(
        event => event.risk_level === 'LOW'
      ).length,
      color: '#22c55e'
    },
    {
      name: 'Medium',
      value: events.filter(
        event => event.risk_level === 'MEDIUM'
      ).length,
      color: '#eab308'
    },
    {
      name: 'High',
      value: events.filter(
        event => event.risk_level === 'HIGH'
      ).length,
      color: '#ef4444'
    },
    {
      name: 'Unknown',
      value: events.filter(
        event => event.risk_level == null
      ).length,
      color: '#64748b'
    }
  ].filter(item => item.value > 0)


  const timeline = events
    .filter(event => event.risk_score != null)
    .slice(-30)
    .map(event => ({
      time: new Date(event.timestamp).toLocaleTimeString(),
      risk: event.risk_score
    }))


  return (

    <section className="mt-8">

      <h2 className="text-2xl font-bold mb-5">
        Security Analytics
      </h2>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">

        {/* Risk Distribution */}

        <div className="bg-[#141d2d] border border-slate-800 rounded-xl p-6">

          <div className="flex items-center gap-3 mb-5">

            <ChartPie className="text-cyan-400" />

            <h3 className="text-lg font-bold">
              Risk Distribution
            </h3>

          </div>

          {riskDistribution.length === 0 ? (

            <p className="text-slate-400">
              No events available.
            </p>

          ) : (

            <ResponsiveContainer width="100%" height={280}>

              <PieChart>

                <Pie
                  data={riskDistribution}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="45%"
                  innerRadius={65}
                  outerRadius={100}
                  paddingAngle={3}
                  stroke="none"
                >

                  {riskDistribution.map(item => (

                    <Cell
                      key={item.name}
                      fill={item.color}
                    />

                  ))}

                </Pie>

                <Tooltip
                  contentStyle={{
                    backgroundColor: '#090e19',
                    border: '1px solid #334155',
                    borderRadius: '8px'
                  }}
                  itemStyle={{ color: '#f1f5f9' }}
                />

                <Legend />

              </PieChart>

            </ResponsiveContainer>

          )}

        </div>


        {/* Risk Timeline */}

        <div className="bg-[#141d2d] border border-slate-800 rounded-xl p-6">

          <div className="flex items-center gap-3 mb-5">

            <TrendingUp className="text-cyan-400" />

            <h3 className="text-lg font-bold">
              Risk Timeline
            </h3>

          </div>

          {timeline.length === 0 ? (

            <p className="text-slate-400">
              No analyzed events available.
            </p>

          ) : (

            <ResponsiveContainer width="100%" height={280}>

              <AreaChart data={timeline}>

                <defs>

                  <linearGradient
                    id="riskGradient"
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="1"
                  >

                    <stop
                      offset="5%"
                      stopColor="#22d3ee"
                      stopOpacity={0.4}
                    />

                    <stop
                      offset="95%"
                      stopColor="#22d3ee"
                      stopOpacity={0}
                    />

                  </linearGradient>

                </defs>

                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="#334155"
                />

                <XAxis
                  dataKey="time"
                  stroke="#94a3b8"
                  tick={{ fontSize: 11 }}
                />

                <YAxis
                  domain={[0, 100]}
                  stroke="#94a3b8"
                />

                <Tooltip
                  contentStyle={{
                    backgroundColor: '#090e19',
                    border: '1px solid #334155',
                    borderRadius: '8px'
                  }}
                  labelStyle={{ color: '#f1f5f9' }}
                  itemStyle={{ color: '#22d3ee' }}
                />

                <Area
                  type="linear"
                  dataKey="risk"
                  name="Risk Score"
                  stroke="#22d3ee"
                  strokeWidth={3}
                  fill="url(#riskGradient)"
                  dot={{ r: 3 }}
                />

              </AreaChart>

            </ResponsiveContainer>

          )}

        </div>

      </div>

    </section>
  )
}