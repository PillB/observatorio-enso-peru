// Los nombres de las 196 provincias y cuántas personas viven en cada departamento. Salen de los archivos que ya usa el sitio
// (``historico/indicadores-provincia.csv`` y ``den_base.json``, censo del INEI); ``test_tablero_temas5.py`` los compara.

/** Personas por departamento, para decir casos por cada 100 mil: Lima siempre tendría más casos solo por tener más gente. */
export const POBLACION = { '01': 453100, '02': 1164927, '03': 445365, '04': 1736155, '05': 676976, '06': 1432452, '07': 1043538, '08': 1295360, '09': 362744, 10: 771443, 11: 1016682, 12: 1362163, 13: 1992917, 14: 1361522, 15: 10570593, 16: 1011102, 17: 185176, 18: 179214, 19: 235538, 20: 2089044, 21: 1169970, 22: 949469, 23: 363409, 24: 250997, 25: 586172 };

/** Las provincias por su código de cuatro dígitos (ubigeo del INEI). */
export const PROVINCIA = {
  '0101': 'Chachapoyas', '0102': 'Bagua', '0103': 'Bongara', '0104': 'Condorcanqui', '0105': 'Luya', '0106': 'Rodríguez de Mendoza', '0107': 'Utcubamba',
  '0201': 'Huaraz', '0202': 'Aija', '0203': 'Antonio Raymondi', '0204': 'Asunción', '0205': 'Bolognesi', '0206': 'Carhuaz', '0207': 'Carlos Fermin Fitzcarrald', '0208': 'Casma', '0209': 'Corongo', '0210': 'Huari', '0211': 'Huarmey', '0212': 'Huaylas', '0213': 'Mariscal Luzuriaga', '0214': 'Ocros', '0215': 'Pallasca', '0216': 'Pomabamba', '0217': 'Recuay', '0218': 'Santa', '0219': 'Sihuas', '0220': 'Yungay',
  '0301': 'Abancay', '0302': 'Andahuaylas', '0303': 'Antabamba', '0304': 'Aymaraes', '0305': 'Cotabambas', '0306': 'Chincheros', '0307': 'Grau',
  '0401': 'Arequipa', '0402': 'Camaná', '0403': 'Caravelí', '0404': 'Castilla', '0405': 'Caylloma', '0406': 'Condesuyos', '0407': 'Islay', '0408': 'La Unión',
  '0501': 'Huamanga', '0502': 'Cangallo', '0503': 'Huanca Sancos', '0504': 'Huanta', '0505': 'La Mar', '0506': 'Lucanas', '0507': 'Parinacochas', '0508': 'Paucar del Sara Sara', '0509': 'Sucre', '0510': 'Victor Fajardo', '0511': 'Vilcas Huamán',
  '0601': 'Cajamarca', '0602': 'Cajabamba', '0603': 'Celendín', '0604': 'Chota', '0605': 'Contumazá', '0606': 'Cutervo', '0607': 'Hualgayoc', '0608': 'Jaén', '0609': 'San Ignacio', '0610': 'San Marcos', '0611': 'San Miguel', '0612': 'San Pablo', '0613': 'Santa Cruz',
  '0701': 'Callao',
  '0801': 'Cusco', '0802': 'Acomayo', '0803': 'Anta', '0804': 'Calca', '0805': 'Canas', '0806': 'Canchis', '0807': 'Chumbivilcas', '0808': 'Espinar', '0809': 'La Convención', '0810': 'Paruro', '0811': 'Paucartambo', '0812': 'Quispicanchi', '0813': 'Urubamba',
  '0901': 'Huancavelica', '0902': 'Acobamba', '0903': 'Angaraes', '0904': 'Castrovirreyna', '0905': 'Churcampa', '0906': 'Huaytará', '0907': 'Tayacaja',
  1001: 'Huánuco', 1002: 'Ambo', 1003: 'Dos de Mayo', 1004: 'Huacaybamba', 1005: 'Huamalies', 1006: 'Leoncio Prado', 1007: 'Marañón', 1008: 'Pachitea', 1009: 'Puerto Inca', 1010: 'Lauricocha', 1011: 'Yarowilca',
  1101: 'Ica', 1102: 'Chincha', 1103: 'Nazca', 1104: 'Palpa', 1105: 'Pisco',
  1201: 'Huancayo', 1202: 'Concepción', 1203: 'Chanchamayo', 1204: 'Jauja', 1205: 'Junín', 1206: 'Satipo', 1207: 'Tarma', 1208: 'Yauli', 1209: 'Chupaca',
  1301: 'Trujillo', 1302: 'Ascope', 1303: 'Bolívar', 1304: 'Chepén', 1305: 'Julcán', 1306: 'Otuzco', 1307: 'Pacasmayo', 1308: 'Pataz', 1309: 'Sánchez Carrión', 1310: 'Santiago de Chuco', 1311: 'Gran Chimu', 1312: 'Virú',
  1401: 'Chiclayo', 1402: 'Ferreñafe', 1403: 'Lambayeque',
  1501: 'Lima', 1502: 'Barranca', 1503: 'Cajatambo', 1504: 'Canta', 1505: 'Cañete', 1506: 'Huaral', 1507: 'Huarochirí', 1508: 'Huaura', 1509: 'Oyón', 1510: 'Yauyos',
  1601: 'Maynas', 1602: 'Alto Amazonas', 1603: 'Loreto', 1604: 'Mariscal Ramón Castilla', 1605: 'Requena', 1606: 'Ucayali', 1607: 'Datem del Marañón', 1608: 'Putumayo',
  1701: 'Tambopata', 1702: 'Manu', 1703: 'Tahuamanu',
  1801: 'Mariscal Nieto', 1802: 'General Sánchez Cerro', 1803: 'Ilo',
  1901: 'Pasco', 1902: 'Daniel Alcides Carrión', 1903: 'Oxapampa',
  2001: 'Piura', 2002: 'Ayabaca', 2003: 'Huancabamba', 2004: 'Morropón', 2005: 'Paita', 2006: 'Sullana', 2007: 'Talara', 2008: 'Sechura',
  2101: 'Puno', 2102: 'Azángaro', 2103: 'Carabaya', 2104: 'Chucuito', 2105: 'El Collao', 2106: 'Huancané', 2107: 'Lampa', 2108: 'Melgar', 2109: 'Moho', 2110: 'San Antonio de Putina', 2111: 'San Román', 2112: 'Sandia', 2113: 'Yunguyo',
  2201: 'Moyobamba', 2202: 'Bellavista', 2203: 'El Dorado', 2204: 'Huallaga', 2205: 'Lamas', 2206: 'Mariscal Cáceres', 2207: 'Picota', 2208: 'Rioja', 2209: 'San Martín', 2210: 'Tocache',
  2301: 'Tacna', 2302: 'Candarave', 2303: 'Jorge Basadre', 2304: 'Tarata',
  2401: 'Tumbes', 2402: 'Contralmirante Villar', 2403: 'Zarumilla',
  2501: 'Coronel Portillo', 2502: 'Atalaya', 2503: 'Padre Abad', 2504: 'Purús',
};
