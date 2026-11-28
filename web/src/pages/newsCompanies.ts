export type NewsCompany = {
  ticker: string;
  name: string;
  query: string;
  location: string;
  lat: number;
  lon: number;
};

// City-level locations for the companies featured on the News globe.
const listings: [string, string, string, string, number, number][] = [
  ["TCS", "Tata Consultancy Services", "TCS.NS", "Mumbai, India", 18.94, 72.83],
  ["INFY", "Infosys", "INFY.NS", "Bengaluru, India", 12.85, 77.66],
  ["WIPRO", "Wipro", "WIPRO.NS", "Bengaluru, India", 12.91, 77.69],
  ["HCLTECH", "HCLTech", "HCLTECH.NS", "Noida, India", 28.57, 77.32],
  ["DRREDDY", "Dr. Reddy’s", "DRREDDY.NS", "Hyderabad, India", 17.42, 78.44],
  ["ITC", "ITC", "ITC.NS", "Kolkata, India", 22.55, 88.35],
  ["META", "Meta Platforms", "Meta Platforms", "Menlo Park, United States", 37.48, -122.15],
  ["MSFT", "Microsoft", "Microsoft", "Redmond, United States", 47.67, -122.12],
  ["AMZN", "Amazon", "Amazon.com", "Seattle, United States", 47.61, -122.33],
  ["TSLA", "Tesla", "Tesla", "Austin, United States", 30.27, -97.74],
  ["KO", "Coca-Cola", "Coca-Cola", "Atlanta, United States", 33.75, -84.39],
  ["WMT", "Walmart", "Walmart", "Bentonville, United States", 36.37, -94.21],
  ["JPM", "JPMorgan Chase", "JPMorgan Chase", "New York, United States", 40.76, -73.98],
  ["SHOP", "Shopify", "Shopify", "Ottawa, Canada", 45.42, -75.7],
  ["NU", "Nubank", "Nubank", "São Paulo, Brazil", -23.55, -46.63],
  ["VALE", "Vale", "Vale S.A.", "Rio de Janeiro, Brazil", -22.91, -43.17],
  ["MELI", "Mercado Libre", "Mercado Libre", "Montevideo, Uruguay", -34.9, -56.16],
  ["SHEL", "Shell", "Shell plc", "London, United Kingdom", 51.5, -0.12],
  ["MC", "LVMH", "LVMH", "Paris, France", 48.87, 2.31],
  ["ASML", "ASML", "ASML", "Veldhoven, Netherlands", 51.42, 5.4],
  ["SAP", "SAP", "SAP SE", "Walldorf, Germany", 49.31, 8.64],
  ["NESN", "Nestlé", "Nestlé", "Vevey, Switzerland", 46.46, 6.85],
  ["NOVO-B", "Novo Nordisk", "Novo Nordisk", "Bagsværd, Denmark", 55.76, 12.46],
  ["NPN", "Naspers", "Naspers", "Cape Town, South Africa", -33.92, 18.42],
  ["MTN", "MTN Group", "MTN Group", "Johannesburg, South Africa", -26.2, 28.05],
  ["EMAAR", "Emaar Properties", "Emaar Properties", "Dubai, United Arab Emirates", 25.2, 55.27],
  ["2222", "Saudi Aramco", "Saudi Aramco", "Dhahran, Saudi Arabia", 26.24, 50.04],
  ["7203", "Toyota", "Toyota Motor", "Toyota, Japan", 35.08, 137.16],
  ["6758", "Sony", "Sony Group", "Tokyo, Japan", 35.63, 139.74],
  ["005930", "Samsung Electronics", "Samsung Electronics", "Suwon, South Korea", 37.26, 127.03],
  ["2330", "TSMC", "TSMC", "Hsinchu, Taiwan", 24.78, 121.01],
  ["D05", "DBS", "DBS Group", "Singapore", 1.28, 103.85],
  ["BHP", "BHP", "BHP Group", "Melbourne, Australia", -37.81, 144.96],
  ["CBA", "Commonwealth Bank", "Commonwealth Bank", "Sydney, Australia", -33.87, 151.21],
  ["AIR", "Air New Zealand", "Air New Zealand", "Auckland, New Zealand", -36.85, 174.76],
];

export const newsCompanies: NewsCompany[] = listings.map(([ticker, name, query, location, lat, lon]) => ({
  ticker, name, query, location, lat, lon,
}));
