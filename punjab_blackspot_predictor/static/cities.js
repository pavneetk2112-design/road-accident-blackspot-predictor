// Reference list of Punjab cities (approximate city-centre coordinates). NOT accident data.
const PUNJAB_CITIES = [
 ["Chandigarh (UT, capital)",30.7333,76.7794],["Mohali (SAS Nagar)",30.7046,76.7179],["Zirakpur",30.6425,76.8173],["Kharar",30.7460,76.6469],
 ["Rupnagar (Ropar)",30.9645,76.5331],["Fatehgarh Sahib",30.6444,76.3947],["Khanna",30.7058,76.2217],["Ludhiana",30.9010,75.8573],
 ["Patiala",30.3398,76.3869],["Sangrur",30.2458,75.8421],["Jalandhar",31.3260,75.5762],["Phillaur",31.0210,75.7900],["Kapurthala",31.3800,75.3800],
 ["Hoshiarpur",31.5143,75.9115],["Amritsar",31.6340,74.8723],["Pathankot",32.2643,75.6421],["Gurdaspur",32.0414,75.4031],["Moga",30.8160,75.1740],
 ["Firozpur",30.9331,74.6225],["Bathinda",30.2110,74.9455],["Faridkot",30.6739,74.7616],["Muktsar",30.4743,74.5160],["Barnala",30.3745,75.5487],["Nawanshahr",31.1250,76.1160]
];
function kmBetween(a,b,c,d){const R=6371,t=x=>x*Math.PI/180,dl=t(c-a),dn=t(d-b);
 const h=Math.sin(dl/2)**2+Math.cos(t(a))*Math.cos(t(c))*Math.sin(dn/2)**2;return 2*R*Math.asin(Math.sqrt(h));}
