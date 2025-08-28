// Utility function to convert numbers to words
export const numberToWords = (num) => {
  if (!num || isNaN(num) || num < 0) return '';
  
  const ones = [
    '', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine',
    'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen',
    'seventeen', 'eighteen', 'nineteen'
  ];
  
  const tens = [
    '', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety'
  ];
  
  const scales = ['', 'thousand', 'million', 'billion'];
  
  const convertHundreds = (n) => {
    let result = '';
    
    if (n >= 100) {
      result += ones[Math.floor(n / 100)] + ' hundred';
      n %= 100;
      if (n > 0) result += ' ';
    }
    
    if (n >= 20) {
      result += tens[Math.floor(n / 10)];
      n %= 10;
      if (n > 0) result += '-' + ones[n];
    } else if (n > 0) {
      result += ones[n];
    }
    
    return result;
  };
  
  // Handle decimal places
  const parts = parseFloat(num).toFixed(2).toString().split('.');
  const integerPart = parseInt(parts[0]);
  const decimalPart = parseInt(parts[1]);
  
  if (integerPart === 0) {
    const decimalWords = decimalPart > 0 ? convertHundreds(decimalPart) + ' pesewa' + (decimalPart === 1 ? '' : 's') : '';
    return decimalWords || 'zero cedis';
  }
  
  let result = '';
  let scaleIndex = 0;
  let tempNum = integerPart;
  
  while (tempNum > 0) {
    const chunk = tempNum % 1000;
    if (chunk > 0) {
      const chunkWords = convertHundreds(chunk);
      if (scales[scaleIndex]) {
        result = chunkWords + ' ' + scales[scaleIndex] + (result ? ' ' + result : '');
      } else {
        result = chunkWords + (result ? ' ' + result : '');
      }
    }
    tempNum = Math.floor(tempNum / 1000);
    scaleIndex++;
  }
  
  // Add "cedis" for the main currency
  result += ' cedi' + (integerPart === 1 ? '' : 's');
  
  // Add decimal part if present
  if (decimalPart > 0) {
    const decimalWords = convertHundreds(decimalPart);
    result += ' and ' + decimalWords + ' pesewa' + (decimalPart === 1 ? '' : 's');
  }
  
  return result.charAt(0).toUpperCase() + result.slice(1);
};

// Format amount in words for display
export const formatAmountInWords = (amount) => {
  if (!amount || isNaN(amount)) return '';
  const words = numberToWords(parseFloat(amount));
  return words ? `Amount in words: ${words}` : '';
};